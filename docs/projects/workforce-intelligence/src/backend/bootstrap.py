"""Load local configuration and resolve production SSM references first."""
from __future__ import annotations

import os
from pathlib import Path
from typing import MutableMapping

from dotenv import load_dotenv


SSM_PREFIX = "aws-ssm:"
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class BootstrapError(RuntimeError):
    """Raised when startup configuration cannot be resolved safely."""


def resolve_ssm_secrets(
    environ: MutableMapping[str, str] | None = None,
    *,
    ssm_client=None,
) -> list[str]:
    """Replace ``aws-ssm:`` environment references with decrypted parameters."""
    environ = os.environ if environ is None else environ
    resolved: list[str] = []
    client = ssm_client
    for key, value in list(environ.items()):
        if not isinstance(value, str) or not value.startswith(SSM_PREFIX):
            continue
        parameter_name = value[len(SSM_PREFIX):].strip()
        if not parameter_name.startswith("/"):
            raise BootstrapError(
                f"{key} has an invalid SSM reference; parameter names must start with '/'."
            )
        if client is None:
            import boto3
            client = boto3.client("ssm", region_name=environ.get("AWS_REGION", "us-east-1"))
        try:
            response = client.get_parameter(Name=parameter_name, WithDecryption=True)
            parameter = response.get("Parameter", {})
            resolved_value = parameter.get("Value")
            if not isinstance(resolved_value, str) or not resolved_value:
                raise ValueError("parameter returned no value")
            environ[key] = resolved_value
            resolved.append(key)
        except Exception as exc:
            raise BootstrapError(
                f"Failed to resolve SSM parameter {parameter_name!r} for {key}."
            ) from exc
    return resolved


def initialize_environment() -> list[str]:
    """Load an optional root `.env`, then resolve all SSM-backed values."""
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    return resolve_ssm_secrets()
