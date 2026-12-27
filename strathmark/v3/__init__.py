"""STRATHMARK V3 experimental and quarantined contract namespace.

``strathmark.v3`` is NOT globally promoted to production authority (see
``docs/adr/002-causal-promotion-gates-and-v3-quarantine.md``).  Top-level
``strathmark`` exposes only the production V2 core and never imports or
re-exports ``strathmark.v3``.

Importing this package performs no configuration, persistence, provider, model,
thread, filesystem, or network work.  Runtime wiring belongs exclusively to
``strathmark.v3.composition``.
"""

from __future__ import annotations

__experimental__: bool = True
__promoted__: bool = False
__authority__: str = "non_production_quarantined"

__all__: tuple[str, ...] = ()
