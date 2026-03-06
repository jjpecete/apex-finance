"""APEX ``setup`` command group -- download and cache ML models (T103).

Usage::

    apex setup models          # download all required NLP models
    apex setup models --dry-run  # list models without downloading
"""

from __future__ import annotations

import click
import structlog

logger = structlog.get_logger("apex.cli.setup")

# ---------------------------------------------------------------------------
# Model registry
# ---------------------------------------------------------------------------

_MODELS: list[dict[str, str]] = [
    {
        "name": "FOMC-RoBERTa",
        "repo": "gtfintechlab/FOMC-RoBERTa",
        "library": "transformers",
        "description": "FOMC statement sentiment classifier",
    },
    {
        "name": "FinBERT",
        "repo": "ProsusAI/finbert",
        "library": "transformers",
        "description": "Financial sentiment analysis model",
    },
    {
        "name": "Fin-E5 (e5-large-v2)",
        "repo": "intfloat/e5-large-v2",
        "library": "sentence-transformers",
        "description": "Financial text embedding model for RAG retrieval",
    },
]


# ---------------------------------------------------------------------------
# Command group
# ---------------------------------------------------------------------------


@click.group()
def setup() -> None:
    """Set up APEX platform dependencies."""
    pass


@setup.command()
@click.option(
    "--dry-run",
    is_flag=True,
    help="List models without downloading",
)
def models(dry_run: bool) -> None:
    """Download and cache required NLP models.

    Downloads FOMC-RoBERTa, FinBERT, and Fin-E5 models using the
    HuggingFace transformers and sentence-transformers libraries.
    Models are cached in the default HuggingFace cache directory
    (~/.cache/huggingface/).
    """
    click.echo("APEX Model Setup")
    click.echo("=" * 50)
    click.echo()

    if dry_run:
        click.echo("Dry run -- listing models without downloading:")
        click.echo()
        for model in _MODELS:
            click.echo(f"  [{model['library']}] {model['name']}")
            click.echo(f"    Repository : {model['repo']}")
            click.echo(f"    Description: {model['description']}")
            click.echo()
        click.echo(f"Total: {len(_MODELS)} models")
        return

    total = len(_MODELS)
    failed: list[str] = []

    for idx, model in enumerate(_MODELS, 1):
        click.echo(f"[{idx}/{total}] Downloading {model['name']} ({model['repo']})...")
        click.echo(f"         Library: {model['library']}")

        try:
            if model["library"] == "transformers":
                _download_transformers_model(model["repo"])
            elif model["library"] == "sentence-transformers":
                _download_sentence_transformers_model(model["repo"])
            else:
                click.echo(f"         Unknown library: {model['library']} -- skipping")
                failed.append(model["name"])
                continue

            click.echo("         Done.")
            click.echo()
            logger.info(
                "model_downloaded",
                model_name=model["name"],
                repo=model["repo"],
            )

        except Exception as exc:
            click.echo(f"         FAILED: {exc}")
            click.echo()
            failed.append(model["name"])
            logger.error(
                "model_download_failed",
                model_name=model["name"],
                repo=model["repo"],
                error=str(exc),
            )

    click.echo("=" * 50)
    if failed:
        click.echo(f"Completed with {len(failed)} failure(s): {', '.join(failed)}")
        click.echo("Re-run 'apex setup models' to retry failed downloads.")
    else:
        click.echo(f"All {total} models downloaded successfully.")


# ---------------------------------------------------------------------------
# Download helpers
# ---------------------------------------------------------------------------


def _download_transformers_model(repo: str) -> None:
    """Download a HuggingFace transformers model (tokenizer + model weights)."""
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    click.echo("         Downloading tokenizer...")
    AutoTokenizer.from_pretrained(repo)

    click.echo("         Downloading model weights...")
    AutoModelForSequenceClassification.from_pretrained(repo)


def _download_sentence_transformers_model(repo: str) -> None:
    """Download a sentence-transformers model."""
    from sentence_transformers import SentenceTransformer

    click.echo("         Downloading sentence-transformer model...")
    SentenceTransformer(repo)
