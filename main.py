"""
TwitterNews Main Orchestrator

This script orchestrates a 3-agent pipeline to:
  1. Search news for Colombian real estate articles (news_research_agent)
  2. Analyze impact and select the most relevant article (impact_analysis_agent)
  3. Generate the post copy for the selected article in one call (post_copy_agent)
  4. Optionally post the generated tweet to Twitter (post_tweet)
  5. Save the posted article to history

Environment / Config:
 - PERPLEXITY_API_KEY (required): API key for Perplexity
 - TWITTER_API_KEY / TWITTER_API_SECRET / TWITTER_ACCESS_TOKEN / TWITTER_ACCESS_TOKEN_SECRET
    (recommended) for posting via Tweepy. CI workflows (GitHub Actions) should set these as secrets.
 - PERPLEXITY_MODEL: Optional model name for Perplexity (e.g., "raptor-mini-preview")

Usage:
 - Locally: ensure config.toml contains keys or use environment variables.
 - In CI: provide secrets in the workflow YAML (see .github/workflows).
"""

# --- Imports (high-level) ---
# - twitternews.config: env/config helpers & source list loader
# - twitternews.history: history persistence (load/save)
# - twitternews.agents: Perplexity-powered agents (news, analysis, writer)
# - twitternews.twitter_utils: posting implementation that reads TWITTER_* from environment
import sys
from twitternews.config import get_api_key, get_twitter_credentials, load_sources
from twitternews.history import load_history, posted_recently, save_history
from twitternews.agents import news_research_agent, impact_analysis_agent, post_copy_agent, tweet_optimizer_agent
from twitternews.twitter_utils import post_tweet, post_tweet_with_image
from twitternews.image_post import build_post_image
from twitternews.utils import TWEET_TARGET_CHARS, TWEET_MAX_CHARS, source_hashtag
import os
import json
from datetime import datetime
from twitternews.instagram_publish import LATEST_POST, POSTS_DIR
import re
from InstagramNews.instagram_post import create_and_optionally_post_instagram



def main():
    """
    Main orchestrator: runs the pipeline and handles I/O.

    Sections:
      1. Startup & Configuration: load API keys, Twitter credentials, and configuration.
      2. Data Loading: load sources.json and post_history.json
      3. Agent Pipeline:
           - Agent 1: Call news_research_agent to find candidate articles
           - Agent 2: Call impact_analysis_agent to pick most relevant article
           - Agent 3: Call post_copy_agent to generate the tweet and the image text
      4. Posting (optional): post_tweet to Twitter (requires TWITTER_* env keys)
      5. History: persist the posted article to avoid reposting
    """

    # -------------------------------
    # --- Startup & Configuration ---
    # -------------------------------

    # Print startup message for visibility in CI logs
    print("Starting the Twitter post generation pipeline...")

    # Perplexity API key - required
    # Will attempt to read PERPLEXITY_API_KEY env var or config.toml
    api_key = get_api_key()

    # Load Twitter credentials: prefer environment, fallback to config.toml
    # These will be exported to os.environ by get_twitter_credentials() if found in config.
    twitter_creds = get_twitter_credentials()
    if len(twitter_creds) < 4:
        # Informative warning: posting may fail if not provided
        # This is not fatal: the pipeline can still run to generate content
        print("Some Twitter credentials are missing. Posting may fail if required credentials are not provided.")
    else:
        print("Twitter credentials loaded.")


    # -------------------------------
    # --- Data Loading ---
    # -------------------------------

    # Load valid sources to search and the existing history of posted URLs
    sources = load_sources()
    history = load_history()

    # One news post every other day (decided 2 Jan 2027, to leave more room for data posts).
    # The workflow runs twice a day because GitHub skips some scheduled runs.
    if posted_recently(history) and "--force" not in sys.argv:
        print("A news post went out today or yesterday. Nothing to do.")
        return

    print(f"Loaded {len(sources)} news sources. Found {len(history)} articles in history.")


    # -------------------------------
    # --- Agent 1: News Research Agent ---
    # -------------------------------

    print("\n[Agent 1/3] Searching for news...")
    found_articles = news_research_agent(api_key, sources)

    # Report results of agent 1
    print("\n--- Found URLs ---")
    if found_articles:
        for article in found_articles:
            # Use getattr for 'date' because search results may not always include it
            print(f"- {getattr(article, 'date', '')}: {article.title} - {article.url}")
    else:
        print("No articles found.")
    print("------------------\n")

    # Filter articles already posted in the last week (history)
    history_urls = [item["url"] for item in history]
    articles = [a for a in found_articles if a.url not in history_urls]
    print(f"Found {len(found_articles)} total articles, {len(articles)} are new.")

    if not articles:
        # If there's nothing new, stop early
        print("No relevant articles found. Exiting.")
        return

    # print(f"\n\nDEBUG\n {found_articles} \n")

    
    # -------------------------------
    # --- Agent 2: Impact Analysis Agent ---
    # -------------------------------

    # Select the most impactful article for the target audience
    print("\n[Agent 2/3] Analyzing articles for impact...")
    most_relevant = impact_analysis_agent(api_key, articles)
    if not most_relevant:
        print("Could not determine the most relevant article. Exiting.")
        return

    print(f"Most relevant article: '{most_relevant.title}'")


    # -------------------------------
    # --- Agent 3: Post copy (one LLM call) ---
    # -------------------------------

    # One call returns the short tweet text and the longer text that goes on the image
    print("\n[Agent 3/3] Generating post copy...")
    tweet, image_text = post_copy_agent(api_key, most_relevant)
    print(f"\n--- Tweet Text ({len(tweet)} characters) ---")
    print(tweet)
    print(f"\n--- Image Text ({len(image_text)} characters) ---")
    print(image_text)
    print("-----------------------\n")

    # The image text aims for TWEET_TARGET_CHARS. Longer ones are optimized once,
    # and the shorter version is kept.
    if len(image_text) > TWEET_TARGET_CHARS:
        print(f"Warning: Image text is {len(image_text)} characters, exceeds the {TWEET_TARGET_CHARS} target.")
        print("Attempting to optimize image text...")
        optimized = tweet_optimizer_agent(api_key, image_text)
        candidates = [t for t in (image_text, optimized) if t]
        image_text = min(candidates, key=len)
        print(f"Image text after optimization: {len(image_text)} characters")

    if len(tweet) > TWEET_MAX_CHARS:
        print(f"Error: Tweet is {len(tweet)} characters, exceeds the {TWEET_MAX_CHARS} character limit.")
        print("Cannot proceed with posting. Please review the optimization logic.")
        return
    print(f"Tweet length: {len(tweet)} characters (limit {TWEET_MAX_CHARS})")
    # -------------------------------
    # --- Add hashtag to tweet ---
    # -------------------------------

    # Add #AldeaAI hashtag to the tweet
    if "#AldeaAI" not in tweet:
        # Check if adding hashtag would exceed character limit
        tweet_with_hashtag = f"{tweet} #AldeaAI"
        tweet = tweet_with_hashtag
        print(f"Added #AldeaAI hashtag. New tweet length: {len(tweet)} characters\n")

    # Add the newspaper name as a second hashtag, e.g. #ElColombiano
    source_tag = source_hashtag(most_relevant.url)
    if source_tag not in tweet:
        tweet = f"{tweet} {source_tag}"
        print(f"Added source hashtag {source_tag}. New tweet length: {len(tweet)} characters\n")


    # # -------------------------------
    # # --- Add website source to tweet ---
    # # -------------------------------
    
    # # Add the source website URL to provide attribution
    # if most_relevant.url:
    #     # Extract domain from URL for cleaner display
    #     domain = most_relevant.url
        
    #     # Create attribution text
    #     source_text = f" {domain}"
        
    #     # Check if adding source would exceed character limit
    #     tweet_with_source = f"{tweet}{source_text}"
    #     tweet = tweet_with_source
    #     print(f"Added source attribution. New tweet length: {len(tweet_with_hashtag) + 23} characters")


    print("\n--- Generated Full Tweet Text ---")
    print(tweet)
    print("-----------------------\n")

    # # --- Instagram Post Generation and Optional Publishing ---
    # try:
    #     instagram_background = "InstagramNews/Backgrounds/InstagramBackground_1.png"
    #     instagram_output = "InstagramNews/generated_instagram_post.png"
    #     roboto_font_path = "InstagramNews/Fonts/Roboto-Regular.ttf"
    #     # Credentials can be set via environment or config if desired
    #     import os
    #     import toml
    #     # Try to load Instagram credentials from environment, then config.toml
    #     insta_user = os.getenv('INSTAGRAM_USER')
    #     insta_pass = os.getenv('INSTAGRAM_PASS')
    #     insta_session = os.getenv('INSTAGRAM_SESSION_FILE', 'InstagramNews/instagram_session.json')
    #     if not insta_user or not insta_pass:
    #         try:
    #             config = toml.load('config.toml')
    #             insta_user = insta_user or config.get('INSTAGRAM_USER')
    #             insta_pass = insta_pass or config.get('INSTAGRAM_PASS')
    #             insta_session = insta_session or config.get('INSTAGRAM_SESSION_FILE', 'InstagramNews/instagram_session.json')
    #         except Exception:
    #             pass
    #     image_path, caption, post_result = create_and_optionally_post_instagram(
    #         tweet,
    #         instagram_output,
    #         font_path=roboto_font_path,
    #         username=insta_user,
    #         password=insta_pass,
    #         article_url=most_relevant.url,
    #         session_file=insta_session
    #     )
    #     print(f"Instagram image generated at: {image_path}")
    #     print(f"Instagram caption: {caption}")
    #     if post_result:
    #         print(f"Instagram post published: {post_result}")
    #     else:
    #         print("Instagram post not published (manual upload or credentials missing)")
    # except Exception as e:
    #     print(f"Instagram post generation failed: {e}")

    # -------------------------------
    # --- Optional: Posting the tweet ---
    # -------------------------------

    # The following code posts the generated tweet to Twitter using credentials from the environment.
    # It is currently enabled on main when valid TWITTER_* credentials are present. If you prefer to
    # TEST LOCALLY without posting, comment out the call to post_tweet or remove the TWITTER_* env entries.
    # The post is published as an image: square background from the article, headline, logo.
    # The image is saved in the repo so the workflow can commit it and Instagram can fetch it.
    # JPEG is the format the Instagram publishing API accepts
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    image_path = os.path.join(POSTS_DIR, f"{stamp}.jpg")
    os.makedirs(POSTS_DIR, exist_ok=True)
    posted_id = None
    try:
        build_post_image(image_text, image_path)
        print(f"Post image created: {image_path}")
        posted_id = post_tweet_with_image(tweet, image_path)
    except Exception as e:
        print(f"Image post failed, falling back to text-only tweet: {e}")

    # Instagram caption: the longer text plus the hashtags (Instagram captions can't link)
    caption = f"{image_text}\n\n#AldeaAI {source_tag}"
    with open(LATEST_POST, "w", encoding="utf-8") as f:
        json.dump({"image": image_path, "caption": caption}, f, ensure_ascii=False, indent=2)

    try:
        if not posted_id:
            posted_id = post_tweet(tweet)
    except Exception as e:
        # Be explicit about failures: often indicates permissions (403) or invalid credentials
        print(f"Failed to post tweet: {e}")

    # Only a successful post marks the article as used. A failed post leaves it in the
    # history file unchanged, so the next run can pick it up again, and the run fails
    # so the problem shows up in GitHub Actions.
    if not posted_id:
        print("Tweet was not posted. Article NOT saved to history.")
        sys.exit(1)

    print(f"Posted tweet id: {posted_id}")
    save_history(most_relevant.url, history)
    print(f"\nArticle '{most_relevant.title}' saved to history.")


if __name__ == "__main__":
    main()
