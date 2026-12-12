"""Shared pieces for the scripts that prepare data posts (see posts_src/semana_*.py)."""
import json
import os
from typing import List

from PIL import Image

from twitternews.data_post import save
from twitternews.scheduled import LINK

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUEUE = os.path.join(ROOT, "scheduled")

# DANE's required citation, word for word (dane.gov.co, términos y condiciones).
DANE = "Fuente: Departamento Administrativo Nacional de Estadística: www.dane.gov.co"
SITE = "https://www.aldeaai.co"
HASHTAGS = "#AldeaAI #MercadoInmobiliario #Vivienda #Bogotá #Medellín"


def link(campaign: str, source: str, path: str = "/") -> str:
    return f"{SITE}{path}?utm_source={source}&utm_medium=social&utm_campaign={campaign}"


def write_post(slug: str, day: str, slides: List[Image.Image], x_text: str, caption: str,
               source_line: str, campaign: str, path: str = "/") -> None:
    """Save the slides as 1.jpg, 2.jpg... and post.json in scheduled/<slug>/."""
    folder = os.path.join(QUEUE, slug)
    names = []
    for i, slide in enumerate(slides, 1):
        names.append(f"{i}.jpg")
        save(slide, os.path.join(folder, names[-1]))
    if len(x_text) > 280:
        raise ValueError(f"{slug}: X text has {len(x_text)} characters (max 280)")
    if LINK.search(x_text):
        raise ValueError(f"{slug}: X text contains a link (X charges $0.20 for posts with links)")
    post = {
        "date": day,
        "images": names,
        "x_text": x_text,
        "instagram_caption": f"{caption}\n\n{source_line}\n\nCalcula gratis el valor estimado de tu propiedad: enlace en la bio.\n\n{HASHTAGS}",
    }
    with open(os.path.join(folder, "post.json"), "w", encoding="utf-8") as f:
        json.dump(post, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{slug}: {len(names)} image(s)")
