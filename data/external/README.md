# Datos externos (`data/external/`)

**Contenido**: Fuentes auxiliares registradas en `config/sources.yaml`.

**Ignorado por Git**: Sí (salvo README).

**Fuentes registradas (ver `config/sources.yaml`)**:
| ID | Nombre | Tipo | Estado |
|----|--------|------|--------|
| SRC01 | INEGI Colisiones | Oficial | ✅ Usada |
| SRC02 | INEGI MGN | Oficial | 🔄 Pendiente |
| SRC03 | OpenStreetMap | Colaborativa | 🔄 Pendiente |
| SRC04 | Aforos vehiculares | Oficial | ❌ Por gestionar |
| SRC05 | Inventario semáforos | Oficial | ❌ Por gestionar |
| SRC06 | Bitácora apagones | Operacional | ❌ Por gestionar |
| SRC07 | NASA POWER | Satélite | ✅ Integrada |
| SRC08 | Censo/DENUE | Oficial | 🔄 Pendiente |

**Quién genera**: Descarga manual o scripts de ingesta (Fase B).

**Notas**: Cada fuente debe tener metadatos: fecha, versión, cobertura, calidad.