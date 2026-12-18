"""Public API for BLEACH iXBRL."""

from .about import AUTHOR as __author__
from .about import VERSION as __version__
from .context_builder import ContextBuilder
from .converter import Converter, convert
from .mapper import Mapper
from .packager import Packager
from .taxonomy_config import TAXONOMIES, get_taxonomy, list_taxonomies
from .validator import Validator

__all__ = [
    "Converter",
    "convert",
    "Mapper",
    "ContextBuilder",
    "Validator",
    "Packager",
    "get_taxonomy",
    "list_taxonomies",
    "TAXONOMIES",
    "__author__",
    "__version__",
]
