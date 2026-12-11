"""Kalibre: kodlama ajanlarının PR açıklamalarındaki test beyanlarını diff'teki kanıtla karşılaştırır."""
from .core import run, summary_text, classify, analyse_sentence

__version__ = "0.1.1"
__all__ = ["run", "summary_text", "classify", "analyse_sentence", "__version__"]
