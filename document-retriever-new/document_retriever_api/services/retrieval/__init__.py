from .synedra.synedra import SynedraRetriever
from .pacs.pacs import PACSRetriever
from .mock.mock import MockRetriever

REGISTRY = {cls.name: cls for cls in (SynedraRetriever, PACSRetriever, MockRetriever)}
