"""小狗去AI味 puppy-humanizer 核心包。"""
from .core import VERSION, STYLES, analyze, rewrite, diff_text, batch_rewrite
__version__ = VERSION
__all__ = ["VERSION", "STYLES", "analyze", "rewrite", "diff_text", "batch_rewrite"]
