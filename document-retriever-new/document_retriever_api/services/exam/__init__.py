from .radcentre.radcentre_exam import RadCentreExamRetriever
from .mock.mock_exam import MockExamRetriever
from .pacs.pacs_exam import PACSExamRetriever

REGISTRY = {cls.name: cls for cls in (RadCentreExamRetriever, MockExamRetriever, PACSExamRetriever)}
