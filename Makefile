.PHONY: install run map app test lint clean help

VENV = .venv
PYTHON = $(VENV)/bin/python
PIP = $(VENV)/bin/pip
RUFF = $(VENV)/bin/ruff
PYTEST = $(VENV)/bin/pytest

help:
	@echo "Comandos disponibles:"
	@echo "  make install   - Crear venv e instalar dependencias (dev)"
	@echo "  make run       - Ejecutar pipeline completo (outputs/ + reports/)"
	@echo "  make map       - Generar solo el mapa interactivo"
	@echo "  make app       - Lanzar Streamlit (app/main.py)"
	@echo "  make test      - Ejecutar pytest"
	@echo "  make lint      - Ejecutar ruff check"
	@echo "  make clean     - Borrar salidas generadas (outputs/, reports/graficas/, *.parquet)"

install: $(VENV)/bin/activate

$(VENV)/bin/activate: pyproject.toml
	python3 -m venv $(VENV)
	$(PIP) install -U pip setuptools wheel
	$(PIP) install -e ".[dev]"

run: install
	$(PYTHON) -m siniestros run

map: install
	$(PYTHON) -m siniestros map

app: install
	$(PYTHON) -m streamlit run app/main.py

test: install
	$(PYTEST)

lint: install
	$(RUFF) check .

clean:
	rm -rf outputs/*
	rm -rf reports/graficas_intersecciones/*
	rm -f data/processed/*_modelo.parquet
	rm -f reports/seleccionado.pdf reports/prueba_reporte.pdf
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true