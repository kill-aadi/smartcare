import logging

from django.apps import AppConfig
from django.conf import settings

logger = logging.getLogger(__name__)


class AiSuggestConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ai_suggest"

    def ready(self):
        if not settings.AI_WARM_ON_STARTUP:
            return
        from ai_suggest.predictor import ModelUnavailable, get_model

        try:
            get_model()  # pay the load cost at start-up, not on a patient's first request
        except ModelUnavailable:
            logger.warning(
                "AI model file not found at %s; suggestions return 503.", settings.AI_MODEL_PATH
            )
