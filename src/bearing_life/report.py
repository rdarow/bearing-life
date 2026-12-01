"""Small helpers for the step-by-step explanations attached to every result."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    """One line of working: what was computed, how, and the result.

    Attributes
    ----------
    title:
        Short name of the step, e.g. ``"Design life multiple"``.
    working:
        The equation with numbers substituted, e.g. ``"x_D = L_D / L_R = 540"``.
    """

    title: str
    working: str

    def __str__(self) -> str:
        return f"{self.title}: {self.working}"


def format_steps(steps: list[Step], indent: str = "  ") -> str:
    """Render steps as a numbered, indented block of text."""
    width = len(str(len(steps)))
    return "\n".join(f"{indent}{i:>{width}}. {s}" for i, s in enumerate(steps, start=1))


def g(x: float, sig: int = 4) -> str:
    """Format a number with ``sig`` significant figures (no scientific notation for normal sizes)."""
    if x == 0:
        return "0"
    if abs(x) >= 1e7 or abs(x) < 1e-4:
        return f"{x:.{sig - 1}e}"
    return f"{x:.{sig}g}" if abs(x) < 10 ** sig else f"{x:,.0f}"
