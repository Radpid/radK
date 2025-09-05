# Database models
from .user import User
from .document import Document

# Import all models to ensure they are registered
__all__ = ["User", "Document"]
