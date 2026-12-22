"""Custom exception handler returning clean, consistent JSON errors without leaking stack traces."""
import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    if isinstance(exc, DjangoValidationError):
        detail = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
        return Response(
            {"error": "validation_error", "detail": detail},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if isinstance(exc, IntegrityError):
        logger.warning("Database integrity error in %s: %s", context.get("view"), exc)
        return Response(
            {
                "error": "conflict",
                "detail": "The request conflicts with existing data or a database constraint.",
            },
            status=status.HTTP_409_CONFLICT,
        )

    response = exception_handler(exc, context)
    if response is not None:
        return response

    logger.exception("Unhandled API exception in %s", context.get("view"))
    return Response(
        {
            "error": "internal_server_error",
            "detail": "An unexpected server error occurred. Please try again later.",
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
