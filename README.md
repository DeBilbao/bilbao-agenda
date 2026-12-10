# Agenda Bilbao

Web estática y bilingüe (castellano / euskera) para consultar la agenda municipal de Bilbao de forma cómoda en móvil, tablet y ordenador.

> **Estado:** fase 1 (pipeline de datos). Ver las fases en [`SPECS.md`](SPECS.md) §7.

- **Misión y requisitos:** [`SPECS.md`](SPECS.md)
- **Instrucciones para agentes de IA:** [`AGENTS.md`](AGENTS.md) (y [`CLAUDE.md`](CLAUDE.md) para Claude Code)

## Datos

Agenda Municipal de Bilbao, publicada por el Ayuntamiento de Bilbao en su portal [Open Data](https://www.bilbao.eus/opendata/es/catalogo/dato-agenda-cultural) con licencia [CC BY 3.0 ES](https://creativecommons.org/licenses/by/3.0/es/).

Web no oficial, sin relación con el Ayuntamiento de Bilbao.

Muestras reales del 10-12-2026, usadas como fixtures en `pipeline/tests/fixtures/`.

## Pipeline de datos

Python ≥ 3.11, solo librería estándar.

```bash
# Generar site/data/agenda.json con los feeds reales
python3 pipeline/build_data.py

# Tests
python3 -m unittest discover -s pipeline/tests -v
```
