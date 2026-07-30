"""
NeuroCity — JSON Schema Validator
====================================
Validates DataFrames against JSON Schema definitions.
Used by all cleaners to ensure output data conforms to spec.
"""

import sys
import json
from pathlib import Path
from typing import List, Dict, Any, Tuple

import pandas as pd
import jsonschema
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import (
    TRAFFIC_SCHEMA_PATH,
    POLLUTION_SCHEMA_PATH,
    CROWD_SCHEMA_PATH,
    LOG_FORMAT,
)

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="DEBUG", colorize=True)


def load_schema(schema_path: Path) -> Dict[str, Any]:
    """Load a JSON schema from disk."""
    with open(schema_path, "r") as f:
        schema = json.load(f)
    return schema


def validate_dataframe(
    df: pd.DataFrame,
    schema: Dict[str, Any],
    sample_size: int = 100,
) -> Tuple[bool, List[str]]:
    """
    Validate a sample of rows from a DataFrame against a JSON schema.

    Args:
        df: The DataFrame to validate.
        schema: The JSON Schema dict to validate against.
        sample_size: Number of random rows to validate (full validation
                     would be too slow for 350k+ rows).

    Returns:
        Tuple of (is_valid, list_of_error_messages)
    """
    errors = []
    validator = jsonschema.Draft7Validator(schema)

    # Sample rows for validation
    sample = df.sample(n=min(sample_size, len(df)), random_state=42)

    required_fields = schema.get("required", [])

    for idx, row in sample.iterrows():
        # Only validate fields that exist in both row and schema
        row_dict = {
            k: v for k, v in row.items()
            if k in schema.get("properties", {})
        }

        # Convert numpy types to Python native types for jsonschema
        row_native = {}
        for k, v in row_dict.items():
            if hasattr(v, "item"):  # numpy scalar
                row_native[k] = v.item()
            elif pd.isna(v):
                row_native[k] = None
            else:
                row_native[k] = v

        validation_errors = list(validator.iter_errors(row_native))
        for error in validation_errors:
            errors.append(f"Row {idx}: {error.path} — {error.message}")

    is_valid = len(errors) == 0
    return is_valid, errors


def validate_traffic(df: pd.DataFrame) -> Tuple[bool, List[str]]:
    """Validate traffic DataFrame against traffic schema."""
    schema = load_schema(TRAFFIC_SCHEMA_PATH)
    # Map our internal columns to schema columns
    df_for_validation = df.rename(columns={"flow": "flow"}).copy()
    return validate_dataframe(df_for_validation, schema)


def validate_pollution(df: pd.DataFrame) -> Tuple[bool, List[str]]:
    """Validate pollution DataFrame against pollution schema."""
    schema = load_schema(POLLUTION_SCHEMA_PATH)
    return validate_dataframe(df, schema)


def validate_crowd(df: pd.DataFrame) -> Tuple[bool, List[str]]:
    """Validate crowd DataFrame against crowd schema."""
    schema = load_schema(CROWD_SCHEMA_PATH)
    return validate_dataframe(df, schema)