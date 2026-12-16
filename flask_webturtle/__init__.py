"""flask-webturtle: serve decoy content to suspected AI scrapers."""

from .extension import WebTurtle
from .signals import SignalContext

__all__ = ["WebTurtle", "SignalContext"]
__version__ = "0.1.0"
