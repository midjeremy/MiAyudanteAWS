# Matriz de controles: Anexo A de ISO/IEC 27001:2022

Declaración de aplicabilidad de Mi Ayudante: los 93 controles del Anexo A (guía de implementación en ISO/IEC
27002:2022), si aplican, en qué estado están y dónde está la evidencia. Sirve para el informe de título y para
priorizar el trabajo pendiente. No es una certificación.

**Alcance:** la plataforma web Mi Ayudante (frontend PHP, API Django, scrapers), su infraestructura en AWS y el
repositorio `midjeremy/MiAyudanteAWS`. El equipo trabaja de forma remota, sin oficinas propias.

**Estados:**

- **Implementado:** el control funciona y hay evidencia.
- **Parcial:** hay algo, pero falta una parte (dicha en *Próximo paso*).
- **Pendiente:** aplica y aún no está.
- **Heredado:** lo cumple AWS dentro del modelo de responsabilidad compartida (centros de datos, hardware).
- **No aplica:** no corresponde al alcance; se dice por qué.

**Última revisión:** 18/12/2026.

## Resumen

| Tema | Controles | Implementado | Parcial | Pendiente | Heredado | No aplica |
|---|---|---|---|---|---|---|
| 5. Organizacionales | 37 | 15 | 15 | 5 | 0 | 2 |
| 6. Personas | 8 | 0 | 3 | 4 | 0 | 1 |
| 7. Físicos | 14 | 0 | 1 | 1 | 11 | 1 |
| 8. Tecnológicos | 34 | 17 | 13 | 1 | 1 | 2 |
| **Total** | **93** | **32** | **32** | **11** | **12** | **6** |

## 5. Controles organizacionales

| Control | Estado | Cómo se cumple / evidencia | Próximo paso |
|---|---|---|---|
| 5.1 Políticas de seguridad de la información | Parcial | `infraestructura_aws/SEGURIDAD.md`, `RUNBOOKS.md`, política de privacidad | Escribir una política de seguridad corta (1 página) aprobada por el equipo |
| 5.2 Roles y responsabilidades | Implementado | Líder Cloud (alarmas, AWS) y responsable de privacidad, con jefe/a de proyecto de suplente (`cumplimiento/RESPONSABLE_PRIVACIDAD.md`, designados el 18/12/2026) | — |
| 5.3 Segregación de funciones | Parcial | Cambios a `main` solo por PR con CI (README, *Flujo de cambios*) | Exigir revisión de otra persona en la protección de la rama `main` |
| 5.4 Responsabilidades de la dirección | Parcial | El equipo y el profesor guía revisan el avance | Que el equipo apruebe la política de 5.1 y esta matriz |
| 5.5 Contacto con las autoridades | Parcial | Runbook 11: aviso de brechas a la Agencia de Protección de Datos Personales | Anotar el canal oficial de la Agencia y del CSIRT de Gobierno en el runbook |
| 5.6 Contacto con grupos de interés especial | No aplica | Proyecto académico sin participación en grupos sectoriales | — |
| 5.7 Inteligencia de amenazas | Parcial | `pip-audit` en CI revisa vulnerabilidades conocidas de las dependencias | Suscribirse a los avisos de seguridad de Django, PHP y Ubuntu |
| 5.8 Seguridad en la gestión de proyectos | Implementado | Requisitos de seguridad y Ley 21.719 en el backlog; PR con CI | — |
| 5.9 Inventario de información y activos | Parcial | Recursos en Terraform (`infraestructura_aws/*.tf`); datos personales en `cumplimiento/REGISTRO_TRATAMIENTO.md` | Listar los activos fuera de Terraform: dominio, buzones, cuenta de OpenAI, secretos de GitHub |
| 5.10 Uso aceptable de la información | Pendiente | — | Incluir reglas de uso aceptable en la política de 5.1 (no copiar datos de producción a equipos personales, etc.) |
| 5.11 Devolución de activos | Pendiente | — | Al salir un integrante: quitar acceso a GitHub, AWS y buzones, y rotar secretos (runbook 12) |
| 5.12 Clasificación de la información | Parcial | De hecho: pública (catálogo), interna (código, docs), confidencial (datos personales, secretos) | Escribir los tres niveles en la política de 5.1 |
| 5.13 Etiquetado de la información | No aplica | Volumen pequeño; la clasificación de 5.12 basta para el alcance | — |
| 5.14 Transferencia de información | Implementado | HTTPS con HSTS; RDS con `DB_SSLMODE=require`; correo con TLS | — |
| 5.15 Control de acceso | Implementado | JWT con revocación, permisos de DRF (`usuarios/permisos.py`), límite de intentos en Nginx y DRF | — |
| 5.16 Gestión de identidades | Implementado | Cuentas individuales; registro con consentimiento; purga de cuentas inactivas | — |
| 5.17 Información de autenticación | Implementado | Hash de contraseñas de Django; doble factor TOTP; códigos de recuperación con hash | — |
| 5.18 Derechos de acceso | Parcial | Staff del admin limitado | Revisar cada semestre quién es staff y quién tiene acceso a AWS y GitHub |
| 5.19 Seguridad en relaciones con proveedores | Parcial | Encargados identificados en `cumplimiento/ENCARGADOS.md` | Cerrar los pendientes de ese documento |
| 5.20 Seguridad en los acuerdos con proveedores | Parcial | OpenAI, Brevo y Cloudflare con DPA; AWS como limitación aceptada (`cumplimiento/ENCARGADOS.md`); correo saliente movido de Gmail a Brevo | Mover el buzón de entrada a uno con DPA |
| 5.21 Seguridad en la cadena de suministro TIC | Implementado | Dependencias fijadas con hash (`requirements-ci.lock`), `pip-audit --strict` en CI | — |
| 5.22 Seguimiento de servicios de proveedores | Pendiente | — | Revisar cada semestre los cambios de términos de AWS, OpenAI y el proveedor de correo |
| 5.23 Seguridad en servicios en la nube | Parcial | Terraform, IMDSv2, cifrado por defecto, buckets privados (`SEGURIDAD.md`) | CloudTrail queda listo para una cuenta propia (el Learner Lab lo bloquea) |
| 5.24 Planificación de la gestión de incidentes | Parcial | Runbooks 4, 5, 11 y 12 | Unificar en un procedimiento de incidentes con roles y plazos |
| 5.25 Evaluación y decisión sobre eventos | Parcial | Alarmas de CloudWatch y monitor externo | Criterio escrito de cuándo un evento es incidente y cuándo brecha de datos |
| 5.26 Respuesta a incidentes | Implementado | Runbooks 3, 4, 7 y 12; vuelta atrás automática en el deploy | — |
| 5.27 Aprendizaje de los incidentes | Parcial | El runbook 5 pide anotar el incidente en el registro de cambios | Plantilla breve de post-mortem |
| 5.28 Recolección de evidencia | Pendiente | — | En el runbook de brechas: guardar logs y snapshot antes de tocar nada |
| 5.29 Seguridad durante una disrupción | Implementado | Restauración sin perder los controles (HTTPS, base privada) en `simulacro_cp13.sh` | — |
| 5.30 Preparación de las TIC para la continuidad | Implementado | RTO/RPO medidos con el simulacro CP-13; respaldos diarios y AMI | — |
| 5.31 Requisitos legales y contractuales | Implementado | Ley 21.719 en `cumplimiento/`; política versionada con consentimiento | — |
| 5.32 Derechos de propiedad intelectual | Parcial | El catálogo se obtiene de sitios públicos de las instituciones | Revisar los términos de uso de INACAP y Duoc UC para el scraping y citar la fuente en el sitio |
| 5.33 Protección de registros | Implementado | Git (historial), versionado del bucket S3, respaldos de RDS | — |
| 5.34 Privacidad y protección de datos personales | Implementado | Política, consentimiento, derechos en *Perfil*, purga, registro de tratamiento | — |
| 5.35 Revisión independiente de la seguridad | Pendiente | — | Pedir una revisión externa (profesor o par) de esta matriz y una prueba de seguridad básica |
| 5.36 Cumplimiento de políticas y normas | Implementado | CI obligatorio; pruebas de la Ley 21.719 (`usuarios/test_ley_21719.py`) | — |
| 5.37 Procedimientos operativos documentados | Implementado | `infraestructura_aws/RUNBOOKS.md` (13 runbooks) | — |

## 6. Controles de personas

| Control | Estado | Cómo se cumple / evidencia | Próximo paso |
|---|---|---|---|
| 6.1 Selección | No aplica | Equipo de estudiantes asignado por el curso | — |
| 6.2 Términos y condiciones de empleo | Pendiente | — | Compromiso firmado por el equipo de cumplir la política de 5.1 |
| 6.3 Concienciación y formación | Parcial | README y runbooks explican los controles | Una sesión corta del equipo sobre la Ley 21.719 y el manejo de secretos |
| 6.4 Proceso disciplinario | Pendiente | — | Acordar qué pasa si alguien incumple (p. ej., pierde el acceso) |
| 6.5 Responsabilidades al terminar o cambiar | Pendiente | — | Ver 5.11: lista de salida de un integrante |
| 6.6 Acuerdos de confidencialidad | Pendiente | — | Cláusula de confidencialidad en el compromiso de 6.2 |
| 6.7 Trabajo remoto | Parcial | Acceso a la EC2 solo con llave; secretos fuera del repositorio | Reglas mínimas para los equipos personales (bloqueo de pantalla, disco cifrado) |
| 6.8 Reporte de eventos de seguridad | Parcial | Alarmas por correo al Líder Cloud | Canal acordado para que cualquiera reporte un evento (y `privacidad@` para externos) |

## 7. Controles físicos

AWS opera los centros de datos. Su cumplimiento (ISO 27001, SOC 2) se puede descargar desde AWS Artifact.

| Control | Estado | Cómo se cumple / evidencia | Próximo paso |
|---|---|---|---|
| 7.1 Perímetros de seguridad física | Heredado | Centros de datos de AWS | — |
| 7.2 Entrada física | Heredado | Centros de datos de AWS | — |
| 7.3 Seguridad de oficinas e instalaciones | No aplica | El equipo no tiene oficinas | — |
| 7.4 Monitoreo de la seguridad física | Heredado | Centros de datos de AWS | — |
| 7.5 Protección contra amenazas físicas y ambientales | Heredado | Centros de datos de AWS | — |
| 7.6 Trabajo en áreas seguras | Heredado | Centros de datos de AWS | — |
| 7.7 Escritorio y pantalla limpios | Pendiente | — | Incluir en las reglas de 6.7 |
| 7.8 Ubicación y protección de equipos | Heredado | Centros de datos de AWS | — |
| 7.9 Seguridad de activos fuera de las instalaciones | Parcial | No se guardan datos de producción en equipos personales | Escribirlo en la política de 5.1 |
| 7.10 Medios de almacenamiento | Heredado | EBS y RDS cifrados; AWS destruye los discos | — |
| 7.11 Servicios de suministro | Heredado | Centros de datos de AWS | — |
| 7.12 Seguridad del cableado | Heredado | Centros de datos de AWS | — |
| 7.13 Mantenimiento de equipos | Heredado | Centros de datos de AWS | — |
| 7.14 Eliminación o reutilización segura de equipos | Heredado | Centros de datos de AWS | — |

## 8. Controles tecnológicos

| Control | Estado | Cómo se cumple / evidencia | Próximo paso |
|---|---|---|---|
| 8.1 Dispositivos de usuario final | Parcial | La llave PEM y el `.env` no se suben al repositorio | Reglas de 6.7 |
| 8.2 Derechos de acceso privilegiado | Parcial | Doble factor en el admin; `ADMIN_EXIGIR_2FA` disponible | Activar `ADMIN_EXIGIR_2FA=True` (acción del equipo en `SEGURIDAD.md`) |
| 8.3 Restricción del acceso a la información | Implementado | Cada persona ve solo sus datos; RDS sin acceso público; bucket privado con enlaces prefirmados | — |
| 8.4 Acceso al código fuente | Implementado | Repositorio público sin secretos; escritura solo para el equipo; `main` por PR | — |
| 8.5 Autenticación segura | Implementado | TOTP de un solo uso, bloqueo tras 5 intentos, límite en Nginx (`nginx-miayudante-*.conf`) | — |
| 8.6 Gestión de la capacidad | Implementado | Alarmas de CPU, almacenamiento y conexiones de RDS (`monitoreo.tf`); presupuesto | — |
| 8.7 Protección contra malware | Parcial | Ubuntu con actualizaciones de seguridad; dependencias auditadas | Confirmar `unattended-upgrades` activo en la EC2 |
| 8.8 Gestión de vulnerabilidades técnicas | Parcial | `pip-audit --strict` en cada PR | Revisar también las dependencias del sistema (PHP, Nginx) y activar alertas de Dependabot |
| 8.9 Gestión de la configuración | Implementado | Terraform con estado remoto en S3; configuración del servidor en `infraestructura_aws/servidor/` | — |
| 8.10 Eliminación de información | Parcial | Supresión desde *Perfil*, purga a los 24 meses, borrado en cascada | Borrar los códigos de recuperación usados (mejora en `REGISTRO_TRATAMIENTO.md`, T6) |
| 8.11 Enmascaramiento de datos | Implementado | Exportación de resultados anónima (`exportar_resultados_anonimos`); KPI-04 sin datos personales | — |
| 8.12 Prevención de fuga de datos | Parcial | `.gitignore` de secretos; el chat no envía la identidad a OpenAI | Activar *secret scanning* y *push protection* de GitHub |
| 8.13 Respaldo de la información | Implementado | RDS diario (7 días), snapshot antes de migrar, AMI, versionado de S3; restauración probada (CP-13) | — |
| 8.14 Redundancia | Parcial | Respaldos y AMI permiten recrear el servicio | Una sola EC2 y RDS sin Multi-AZ: aceptado por costo del Learner Lab |
| 8.15 Registro (logging) | Parcial | Logs de Nginx, Gunicorn y cron con rotación | CloudTrail cuando haya cuenta propia; registrar acciones del admin (Django ya guarda `LogEntry`) |
| 8.16 Actividades de monitoreo | Implementado | CloudWatch, `monitor_salud.py`, monitor externo en GitHub Actions | — |
| 8.17 Sincronización de relojes | Heredado | EC2 usa Amazon Time Sync Service (`chrony`) | — |
| 8.18 Uso de programas utilitarios privilegiados | Parcial | Solo el usuario `ubuntu` con llave entra a la EC2 | Documentar quién tiene la llave |
| 8.19 Instalación de software en sistemas operativos | Implementado | Lo instala el deploy desde el repositorio; dependencias con hash | — |
| 8.20 Seguridad de redes | Implementado | Grupos de seguridad: 80/443 abiertos, 5432 solo desde la EC2 (`main.tf`) | — |
| 8.21 Seguridad de los servicios de red | Implementado | TLS con certbot y HSTS; cabeceras de seguridad | — |
| 8.22 Segregación de redes | Parcial | RDS separada por grupo de seguridad y sin IP pública | SSH abierto a Internet (`SEGURIDAD.md`, punto 5): cerrarlo con un runner propio |
| 8.23 Filtrado web | No aplica | El servidor no navega; las salidas son a OpenAI, SMTP y los sitios del scraper | — |
| 8.24 Uso de criptografía | Implementado | TLS, RDS y EBS cifrados en reposo, hash de contraseñas y códigos | — |
| 8.25 Ciclo de vida de desarrollo seguro | Implementado | PR, CI con pruebas, auditoría de dependencias y validación del esquema OpenAPI | — |
| 8.26 Requisitos de seguridad de las aplicaciones | Implementado | CSP y cabeceras (A.8.26 en `nginx-miayudante-cabeceras-*.conf`), límites de intentos, validación de entradas | — |
| 8.27 Arquitectura e ingeniería de sistemas seguros | Implementado | Base privada, proxy único, mínimo privilegio con rol de instancia (`credenciales_aws.py`) | — |
| 8.28 Codificación segura | Parcial | ORM de Django (sin SQL concatenado), SonarCloud (`.sonarcloud.properties`) | Revisar los hallazgos de SonarCloud antes de cada entrega |
| 8.29 Pruebas de seguridad en desarrollo y aceptación | Parcial | Pruebas de 2FA, bloqueo, cierre de sesión y Ley 21.719; prueba de humo | Un escaneo dinámico básico (p. ej., OWASP ZAP) contra un entorno de prueba |
| 8.30 Desarrollo externalizado | No aplica | Todo el desarrollo lo hace el equipo | — |
| 8.31 Separación de entornos | Parcial | Desarrollo local y producción separados; el simulacro CP-13 usa una copia | No hay entorno de staging permanente: aceptado por costo |
| 8.32 Gestión de cambios | Implementado | PR, CI, snapshot previo, prueba de humo y vuelta atrás automática | — |
| 8.33 Información de prueba | Implementado | Las pruebas crean sus propios datos; no se copian datos de producción | — |
| 8.34 Protección durante pruebas de auditoría | Pendiente | — | Acordar ventana y alcance antes de cualquier prueba sobre producción (ver 5.35) |

## Pendientes priorizados

1. **Proveedores (5.20):** mover el buzón de entrada de Gmail a uno con DPA (`cumplimiento/ENCARGADOS.md`). El DPA de OpenAI ya está firmado (17/12/2026).
2. **Acceso privilegiado (8.2):** activar `ADMIN_EXIGIR_2FA=True`.
3. **Política de seguridad (5.1, 5.10, 5.12, 6.2, 6.6, 6.7):** un documento de una página que cubra uso aceptable,
   clasificación, trabajo remoto y confidencialidad, aceptado por cada integrante.
4. **Incidentes (5.24, 5.25, 5.28):** un procedimiento único con criterios y recolección de evidencia.
5. **Fuga de datos y vulnerabilidades (8.8, 8.12):** activar Dependabot, *secret scanning* y *push protection*.
6. **Altas y bajas del equipo (5.11, 5.18, 6.5):** lista de salida y revisión semestral de accesos.
