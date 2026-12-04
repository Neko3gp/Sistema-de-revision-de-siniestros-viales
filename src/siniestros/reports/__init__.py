"""Módulo de reportes y generación de PDFs/HTML."""

from .intersection_report import generate_intersection_report
from .pdf_ficha import write_pdf_report

__all__ = ["write_pdf_report", "generate_intersection_report"]
