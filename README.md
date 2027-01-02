# TwitterNews & InstagramNews

## Overview
This project automates the process of finding, analyzing, and posting news about Colombian real estate to Twitter and Instagram.

- **Twitter:** Generates and posts a concise tweet with a link to the article.
- **Instagram:** Uses the same text (excluding the link) to generate an image post with a background and Roboto font. The link is placed in the Instagram post description or comments. Optionally, the post can be published automatically to Instagram.

## Instagram Posting Workflow
1. After generating the tweet text, the same text (minus the link) is rendered onto an image using `InstagramNews/Backgrounds/InstagramBackground_1.png` and the Roboto font.
2. The link is extracted from the tweet and used as the Instagram caption/description.
3. The image is saved to `InstagramNews/generated_instagram_post.png`.
4. If Instagram credentials are provided, the image and caption are posted automatically using the [instagrapi](https://github.com/adw0rd/instagrapi) library.
5. If credentials are not provided, the image and caption are generated for manual upload.

## Usage
- Ensure you have the required dependencies:
  - `Pillow` for image generation
  - `instagrapi` for Instagram posting (optional, only if you want to auto-post)
- Place the Roboto font file (`Roboto-Regular.ttf`) in the project root or update the path in `main.py`.
- Instagram credentials can be set in `main.py` or via environment variables.

## Example
After running the pipeline, you will see output indicating the location of the generated Instagram image and the caption to use. If credentials are set, the post will be published automatically.

## File Structure
- `main.py`: Orchestrates the pipeline and now calls the Instagram post generator.
- `InstagramNews/instagram_post.py`: Contains functions for generating and posting Instagram images.
- `InstagramNews/Backgrounds/InstagramBackground_1.png`: Background image for Instagram posts.

## Configuration
- Twitter and Perplexity API keys are managed via `config.toml` or environment variables.
- Instagram credentials (optional) can be set as environment variables or directly in `main.py`.

## Dependencies
```
pip install Pillow instagrapi
```

## Notes
- The Instagram auto-post feature is optional. If you do not provide credentials, you can upload the generated image and caption manually.
- The Roboto font file must be available for best results.

## Data posts (scheduled/)

Prepared data posts (official statistics and Aldea's own aggregates) wait in `scheduled/YYYY-MM-DD-slug/`
with their images and `post.json`. The workflow `scheduled_posts.yml` runs three times each morning
(Colombia time) and publishes, per platform, the oldest post that is due and not yet published,
recording it in `scheduled_history.json`. X gets the images and text without links (a link raises the price from $0.015 to $0.20); Instagram
gets a single image or a carousel.

Posts are built locally with the scripts in `posts_src/` (one per batch, with the sources noted at the
top) and `twitternews/data_post.py` (brand slides: number, bars, lines). Building needs matplotlib;
publishing only needs requests and tweepy.

The news bot posts every other day: the workflow has two slots because GitHub skips some scheduled runs,
and `main.py` stops if a news post went out that day or the day before.

## Instagram token

Instagram Login tokens last 60 days. `refresh_instagram_token.yml` renews the token every Monday and
saves it back into the `INSTAGRAM_ACCESS_TOKEN` secret. For that it needs the secret
`INSTAGRAM_TOKEN_UPDATER`: a fine-grained GitHub token, resource owner AldeaAI, only this repository,
permission "Secrets: read and write". If the token is ever invalidated (password change), generate a
new one in the Meta app (Instagram → API setup with Instagram login) and paste it into the secret.
