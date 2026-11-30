# GymFlow (prototipo) — Ingeniería de Software, Unidad 3

Prototipo funcional en **Python + Django** del caso GymFlow: tutoriales por máquina, rutinas personalizadas
asignadas por entrenadores, bitácora de progreso y Versión Pro (GymEspacio).

## Requisitos
Python 3.10+ (se recomienda 3.12) y pip.

## Puesta en marcha (desarrollo)

```bash
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Variables de entorno (Windows PowerShell: $env:DJANGO_DEBUG="1")
export DJANGO_DEBUG=1

python manage.py makemigrations core
python manage.py migrate
python manage.py seed_demo           # datos y cuentas de demostración
python manage.py runserver
```

Abrir http://127.0.0.1:8000/

En desarrollo el correo de confirmación (HU1) se imprime en la consola donde corre `runserver`.

### Cuentas demo (solo desarrollo; contraseña `GymFlow#Demo2026`)
| Rol | Correo |
|---|---|
| Entrenador | entrenador@gymflow.test |
| GymUser | cliente1@gymflow.test / cliente2@gymflow.test |
| GymEspacio | gimnasio@gymflow.test |

Administrador: `python manage.py createsuperuser` y entrar a `/admin/` (agregar máquinas con su video de YouTube/Vimeo).

## Pruebas
```bash
python manage.py test
```

## Funcionalidades ↔ Historias de usuario
| HU | Implementación |
|---|---|
| HU1 registro de perfil | `/registro/` (correo, contraseña, peso, altura) + correo de confirmación |
| HU2 tutoriales | `/maquinas/` y detalle con video embebido y descripción |
| HU3 asignar rutinas | `/rutinas/nueva/` (entrenador elige cliente, ejercicios, series y repeticiones) |
| Bitácora | `/bitacora/` (GymUser registra) y `/clientes/` (entrenador revisa) |
| Versión Pro | `/pro/` (registro Pro, pago simulado, verificación de membresía) |

## Seguridad aplicada (OWASP Top 10 2021)
| Riesgo | Medida |
|---|---|
| A01 Control de acceso | `role_required`, filtrado por propietario (IDOR → 404), el rol no se puede elegir al registrarse |
| A02 Fallas criptográficas | Contraseñas con hash PBKDF2, peso/altura cifrados (Fernet), HTTPS/HSTS y cookies `Secure` en producción |
| A03 Inyección | ORM parametrizado, escape automático de plantillas (XSS), CSP sin scripts inline, validación de URLs de video |
| A04 Diseño inseguro | Validaciones de rango en formularios y modelos, mínimo de 10 caracteres en contraseña |
| A05 Configuración | Secretos por variables de entorno, `DEBUG` apagado por defecto, ruta de admin configurable, errores 403/404/500 genéricos |
| A07 Autenticación | Bloqueo tras 5 intentos fallidos (15 min), confirmación de correo, registro sin enumeración de cuentas, sesión de 2 h |
| A09 Registro y monitoreo | Tabla `AuditLog` (login, bloqueos, accesos denegados, creación de rutinas, pagos) |

## Variables de entorno para producción
`DJANGO_SECRET_KEY`, `FIELD_ENCRYPTION_KEY` (generar con
`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`),
`DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `POSTGRES_*`, `EMAIL_*`, `DJANGO_ADMIN_URL`.
Con `DJANGO_DEBUG` apagado se exige HTTPS. Servir estáticos con `collectstatic` (Nginx, S3/CloudFront o WhiteNoise)
y ejecutar con gunicorn.

## Despliegue en contenedores (evidencia "cloud-ready")
Incluye `Dockerfile`, `docker-compose.yml` (aplicación + PostgreSQL), `requirements-prod.txt` (gunicorn, WhiteNoise, psycopg)
y un health check en `/salud/` para balanceadores de carga (ALB de AWS, etc.).

```bash
# crear .env con DJANGO_SECRET_KEY y FIELD_ENCRYPTION_KEY (ver sección anterior)
docker compose up --build
```
La misma imagen puede ejecutarse en AWS (ECS/Fargate o Elastic Beanstalk) o en una plataforma PaaS (Render, Railway).

## Subir a GitHub
```bash
git init && git add . && git commit -m "GymFlow prototipo U3"
git branch -M main
git remote add origin https://github.com/<usuario>/gymflow.git
git push -u origin main
```

## Confirmación de correo con Supabase (opcional)
Si se definen `SUPABASE_URL` y `SUPABASE_ANON_KEY`, al registrarse Supabase Auth envía por correo un código de
confirmación y el usuario lo ingresa en `/confirmar-codigo/`. Sin esas variables se usa el correo de Django (consola/SMTP).
La contraseña real del usuario nunca se envía a Supabase.

## Entrega: Render + Supabase (BD) + datos demo + chatbot con IA
- **Render**: `render.yaml` y `build.sh` (ver guía de despliegue). Variables: `FIELD_ENCRYPTION_KEY`, `POSTGRES_*` (Supabase), `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `AI_API_KEY`.
- **Base de datos Supabase**: se conecta con las variables `POSTGRES_*` existentes (`POSTGRES_SSLMODE=require`).
- **Datos demo (≥1000 registros)**: `python manage.py seed_masivo` (idempotente; contraseña demo `GymFlow#Demo2026`).
- **Chatbot con IA**: si se define `AI_API_KEY` (por defecto Groq, API compatible con OpenAI), FlowBot responde con IA; si falla o no hay clave, usa las respuestas por reglas.
