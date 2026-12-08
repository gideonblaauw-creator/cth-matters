# Plan de carpetas Drive — Erasmus+ CBHE Strand 1 FODESEP

**Estado:** propuesta para creación manual por Gideon/desk (el agente no crea Drive).  
**Fecha:** 8 dic. 2026

## Pack espejo en repositorio

**No se encontró** en `cth-matters` un pack 2026 con `FOLDER-PLAN.md`, `BUDGET.md` y `SUPPORTING-DOCS.md` fuera de este borrador (búsqueda en repo, dic. 2026).

**Pack más cercano usado como espejo de nombres y niveles:**

`fodesep/erasmus-strand1/` (rama `drafts/fodesep-erasmus-strand1-2026-12-07`, PR #179)

| Archivo en repo (espejo) | Rol |
|--------------------------|-----|
| `nota-ideas-strand1.md` | Alineación pre-propuesta |
| `esqueleto-propuesta.md` | Mapa Part B / criterios |
| `fuentes.md` | URLs normativas |

Este plan **extiende** ese pack con subcarpeta `proposal/` (entregables E1) y replica la misma lógica en Drive.

---

## Estructura propuesta en Google Drive

Raíz sugerida (nombre exacto **[POR CONFIRMAR convención CTH/FODESEP]**):

`FODESEP / Erasmus+ / 2027 / CBHE-Strand1-Region10 / ORINOCO-AMAZON-IA /`

```
ORINOCO-AMAZON-IA/
├── 00_Admin/
│   ├── Call-ERASMUS-EDU-2027-CBHE-REGION-10/     # PDFs y capturas FTOP [POR CONFIRMAR al publicar]
│   ├── PIC-y-registro-beneficiarios/
│   ├── Calendario-y-hitos.xlsx                   # hacia 9-feb-2027
│   └── Correspondencia/                          # sin correos externos en este borrador
├── 01_Alineacion-interna/                        # espejo nota-ideas + reuniones
│   ├── nota-ideas-strand1.md                     # copia desde repo
│   ├── esqueleto-propuesta.md
│   ├── fuentes.md
│   └── Actas/                                    # reunión 7-dic-2026 [POR CONFIRMAR minuta formal]
├── 02_Propuesta-FTOP/
│   ├── Part-B_narrativa/
│   │   ├── PROPUESTA.md                          # fuente
│   │   ├── PROPUESTA.docx                        # membrete CTH
│   │   └── PROPUESTA.pdf
│   ├── Part-A_C_formularios/                     # exportaciones FTOP [POR CONFIRMAR]
│   ├── Presupuesto/
│   │   ├── BUDGET.md
│   │   └── Budget-lump-sum_FTOP.xlsx             # [POR CONFIRMAR plantilla oficial]
│   └── Indicadores-Part-C/                       # [POR CONFIRMAR]
├── 03_Socios/
│   ├── PARTNERS.md
│   ├── Cartas-interes/                           # CEU, WUR, IES CO/BR [POR CONFIRMAR]
│   ├── ECHE/                                     # socios UE
│   └── Convenios-borrador/                       # partnership / consortium agreement
├── 04_Soporte-tecnico/
│   ├── SUPPORTING-DOCS.md
│   ├── Analisis-necesidades/                     # FODESEP [POR CONFIRMAR]
│   ├── Impulsa/                                  # piloto nacional
│   └── CTH-Datalab-living-lab/                   # esbozo 1-2 pp. [POR CONFIRMAR]
├── 05_Comunicacion/
│   ├── Identidad-visual/
│   └── Plan-difusion-borrador/
└── 99_Archivo/
    └── FOLDER-PLAN.md                            # este documento en Drive
```

---

## Permisos y HITL

| Paso | Responsable | Notas |
|------|-------------|-------|
| Crear árbol de carpetas | Gideon / desk | A partir de este plan |
| Cargar entregables E1 | CTH (rama Git) → sync manual o script **[POR CONFIRMAR]** | Rutas en `docs/fodesep/erasmus-strand1/proposal/` |
| Compartir con Vanessa | HITL separado | **No ejecutado** en esta tarea |

---

## Mapeo repo ↔ Drive

| Ruta Git (`cursor/fodesep-erasmus-strand1-proposal-e1`) | Carpeta Drive |
|----------------------------------------------------------|---------------|
| `docs/fodesep/erasmus-strand1/proposal/PROPUESTA.md` | `02_Propuesta-FTOP/Part-B_narrativa/` |
| `docs/fodesep/erasmus-strand1/proposal/PROPUESTA.docx` | idem |
| `docs/fodesep/erasmus-strand1/proposal/PROPUESTA.pdf` | idem |
| `docs/fodesep/erasmus-strand1/proposal/BUDGET.md` | `02_Propuesta-FTOP/Presupuesto/` |
| `docs/fodesep/erasmus-strand1/proposal/PARTNERS.md` | `03_Socios/` |
| `docs/fodesep/erasmus-strand1/proposal/SUPPORTING-DOCS.md` | `04_Soporte-tecnico/` |
| `fodesep/erasmus-strand1/*.md` | `01_Alineacion-interna/` |