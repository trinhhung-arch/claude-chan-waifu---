"""Cửa sổ nhân vật trên màn hình (Character) và đường chuyển động theo cảm xúc (motion)."""
from ._art import CRAWL_RATE, crawl_frames, food_image, overlay, pixel_art, warm_crawl
from ._character import Character
from ._motion import motion, rubbed, split_pages, spun

__all__ = ["CRAWL_RATE", "Character", "crawl_frames", "food_image", "motion", "overlay", "pixel_art", "rubbed", "split_pages", "spun", "warm_crawl"]
