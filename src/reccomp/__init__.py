# -*- coding: UTF-8 -*-
"""Recursive (de)compression module.

"""
from .__info__ import __author__, __copyright__, __license__, __version__
from .base import InvalidInput, PatoolError
from .compressor import Compressor
from .decompressor import Decompressor


__all__ = ["Compressor", "Decompressor", "InvalidInput", "PatoolError"]
