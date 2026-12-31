"""ORM models package.

Importing this package registers every model on ``Base.metadata`` so
Alembic can discover them for autogenerate and metadata inspection.
"""

from app.models.calendar_event import CalendarEvent, CalendarEventKind, CalendarEventStatus
from app.models.notification import Notification, Recurrence
from app.models.notification_recipient import NotificationRecipient
from app.models.person import Person
from app.models.recipe import Recipe, RecipeIngredient
from app.models.shopping_list_item import ShoppingListItem
from app.models.topic import Topic, TopicSummary, TopicTolerance

__all__ = [
    "CalendarEvent",
    "CalendarEventKind",
    "CalendarEventStatus",
    "Notification",
    "NotificationRecipient",
    "Person",
    "Recipe",
    "RecipeIngredient",
    "Recurrence",
    "ShoppingListItem",
    "Topic",
    "TopicSummary",
    "TopicTolerance",
]
