"""Honkai: Star Rail clients, data models and text utilities."""

from . import models
from .client import HSRClient
from .text import format_description, plain_text

HonkaiStarRailClient = HSRClient

__all__ = ["HSRClient", "HonkaiStarRailClient", "format_description", "models", "plain_text"]
