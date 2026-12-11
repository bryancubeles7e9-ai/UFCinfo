# Cuentas y guardado del seguimiento

CageInfo permite crear una cuenta con nombre de usuario y contraseña e iniciar/cerrar sesión. La lista de luchadores seguidos se guarda en el servidor y se recupera al acceder con la misma cuenta desde otro ordenador. Los eventos oficiales y los perfiles siguen siendo datos compartidos del catálogo; no se guardan copias de ellos por usuario.

## Probar en este ordenador

Desde la raíz del proyecto:

```bash
python3 server.py
```

Abre `http://127.0.0.1:8780`. Python 3.10 o posterior, con soporte para `hashlib.scrypt`, es suficiente; no hay paquetes adicionales. Live Server y `python3 -m http.server` permiten usar la web como invitado pero no ejecutan la API de cuentas.

La base de datos se guarda en `.ufcinfo-data/accounts.sqlite3`, fuera de los archivos publicados y excluida de Git. No borres esa carpeta si quieres conservar las cuentas. Las sesiones duran 30 días y el cierre de sesión invalida la sesión de ese navegador.

Al crear una cuenta puedes añadir los luchadores que sigues como invitado. Al entrar en una cuenta existente se carga su seguimiento; no se mezcla automáticamente con el del invitado. Cada cuenta tiene una caché local separada. Al salir vuelve el seguimiento del invitado. Solo la lista de luchadores seguidos se sincroniza entre ordenadores: el tema, las carteleras imaginarias y los datos históricos permanecen en el navegador y en las copias exportadas.

Los cambios se envían automáticamente después de seguir o dejar de seguir. Si falla la conexión, se conservan en la caché de esa cuenta y el estado indica que están pendientes; puedes reintentarlos. Al iniciar sesión de nuevo se recuperan los cambios pendientes. Los cambios concurrentes en otros dispositivos se combinan por adiciones/eliminaciones respecto a la última copia conocida, sin reemplazar listas enteras sin comprobar su versión. Al volver a la pestaña y cada minuto se comprueba el seguimiento guardado. Las credenciales nunca se guardan en `localStorage`.

## Publicar para acceder desde cualquier ordenador

El servidor web y la base de datos necesitan alojamiento público con HTTPS y almacenamiento persistente. GitHub Pages publica archivos estáticos y no ejecuta `server.py`.

Se incluye `render.yaml` para publicar el proyecto existente en Render como servicio Python con un disco persistente de 1 GB. **Este archivo describe un servicio de pago; no lo despliega ni contrata por sí solo.** Revisa el importe en Render antes de aceptar la creación. Los discos persistentes solo están disponibles para servicios de pago, según [Render](https://render.com/docs/disks). Un servicio gratuito con SQLite local perdería las cuentas al reiniciarse o desplegarse, según [sus limitaciones](https://render.com/docs/free).

Para publicar esta configuración hay que conectar una cuenta de Render y disponer de los cambios del proyecto en el repositorio GitHub. La configuración usa:

- Comando de compilación: `python3 -m py_compile server.py`.
- Inicio: `python3 server.py --host 0.0.0.0 --port $PORT --database /var/data/accounts.sqlite3`.
- Disco montado en `/var/data`.
- Comprobación de estado: `/api/health`.
- Origen HTTPS: `RENDER_EXTERNAL_URL`, que proporciona Render. Con un dominio propio, configura `OCTAGON_PUBLIC_ORIGIN=https://tu-dominio` para que las peticiones y las cookies usen ese origen.

También puede ejecutarse en otro servidor Python detrás de un proxy HTTPS. Configura el origen público exacto con `--public-origin https://tu-dominio`, conserva la cabecera `Host` original y guarda la base de datos en un volumen permanente. El servicio sirve exclusivamente `index.html`, `assets/` y la API; no publica fuentes Python, documentación, archivos ocultos ni la base de datos.

## API

| Método y ruta | Función |
| --- | --- |
| `POST /api/auth/register` | Crea la cuenta; acepta nombre de usuario, contraseña y seguimiento inicial opcional. |
| `POST /api/auth/login` | Inicia una sesión y devuelve el seguimiento. |
| `GET /api/auth/session` | Recupera la sesión actual. |
| `POST /api/auth/logout` | Invalida la sesión actual. |
| `GET /api/me/following` | Recupera el seguimiento y su revisión. |
| `PUT /api/me/following` | Guarda una lista válida con comprobación de revisión. |
| `GET /api/health` | Estado del servidor, sin información de cuentas. |

Las contraseñas requieren al menos 12 caracteres al registrarse y se almacenan derivadas mediante scrypt con sal individual. Las sesiones usan identificadores aleatorios en cookies HttpOnly y SameSite; en el origen público HTTPS también son Secure. Las mutaciones comprueban origen y, para una sesión autenticada, un token CSRF. Los intentos de acceso se limitan por nombre de usuario y dirección de conexión. La actualización exige autenticación y siempre afecta a la cuenta de la sesión; no acepta un identificador de usuario suministrado por el cliente.

Esta primera versión no incluye verificación por correo ni recuperación de contraseña. No se envían emails. No publiques la base de datos ni sus copias.

## Verificación

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
node tests/test-account-sync.mjs
node tests/test-following.mjs
```

Las pruebas de API usan una base temporal y un puerto local efímero. Comprueban registro, acceso desde dos clientes, aislamiento, persistencia, conflictos de revisión, origen, CSRF, expiración y cierre de sesión, contraseñas derivadas, límites de intentos y protección de archivos privados.

## Nombres de usuario únicos

Las nuevas cuentas usan nombres de 3 a 24 caracteres: letras ASCII, números, guiones y guiones bajos. Se guardan en minúsculas y un índice único de SQLite impide duplicados, incluso con registros simultáneos. La contraseña sigue requiriendo al menos 12 caracteres y se almacena derivada con scrypt.

Al arrancar, el servidor migra automáticamente las cuentas antiguas: conserva su identificador, contraseña, seguimiento y sesiones. Para esas cuentas, el nombre de usuario inicial es su correo anterior; pueden usarlo en el formulario de inicio de sesión. Las cuentas nuevas no piden correo.

Los usuarios se almacenan en la tabla `users` de `accounts.sqlite3`. En Render, debe existir el disco persistente montado en `/var/data` y el comando de inicio debe usar `--database /var/data/accounts.sqlite3` para conservarlos tras reinicios y despliegues.

## Entrar con Google

El diálogo de acceso ofrece **«Continuar con Google»** (OpenID Connect con código de autorización, solo biblioteca estándar de Python). El botón solo aparece si el servidor tiene configuradas `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET`.

- **Primera vez:** Google devuelve el email verificado y un identificador de la cuenta. Si ninguna cuenta tiene ese identificador ni ese email verificado, la persona elige su nombre de usuario (el que se ve en el ranking) y se crea la cuenta, sin contraseña propia.
- **Siguientes veces:** entra directamente. Si el email de Google coincide con el email verificado de una cuenta existente, se une a ella.
- **Cuentas con contraseña:** desde «Tu cuenta» pueden pulsar **«Vincular con Google»** y desde entonces entrar de las dos formas.
- **Seguridad:** cada intento usa un `state` de un solo uso (guardado como huella en `oauth_states` y atado a una cookie del navegador, 10 minutos); el ID token se pide directamente a Google con el secreto del cliente y se comprueban emisor, audiencia, caducidad y email verificado. Las cuentas creadas con Google no aceptan contraseña y confirman su borrado escribiendo su nombre de usuario.
- **Datos:** columnas `email`, `email_verified`, `google_sub` y `has_password` en `users` (se añaden solas al arrancar). Se exportan con «Descargar mis datos» y se borran con la cuenta. La política de privacidad lo explica.

**Activarlo** (una vez):

1. En Google Cloud Console, en el mismo proyecto de la clave de YouTube: «APIs y servicios» › «Pantalla de consentimiento de OAuth» (tipo externo; nombre CageInfo; email de asistencia; dominio autorizado `onrender.com`; enlace a `https://ufcinfo.onrender.com/privacidad`). Publicar la aplicación («En producción»): con los permisos `openid`, `email` y `profile` no hace falta verificación de Google.
2. «Credenciales» › «Crear credenciales» › «ID de cliente de OAuth» › «Aplicación web». Orígenes de JavaScript autorizados: `https://ufcinfo.onrender.com`. URI de redireccionamiento autorizado: `https://ufcinfo.onrender.com/api/auth/google/callback`.
3. En Render (servicio ufcinfo › Environment), añadir `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` con los valores de ese cliente. Render reinicia el servicio y el botón aparece.

Si se cambia de dominio, hay que añadir el nuevo origen y la nueva URI de redireccionamiento en Google Cloud.

## Email de la cuenta y contraseña olvidada

- **Añadir el email:** en «Tu cuenta», la persona escribe su email y recibe un enlace de confirmación (24 horas, un solo uso). Solo cuenta cuando lo abre. Un email confirmado no puede estar en dos cuentas. Las cuentas creadas con Google ya lo tienen confirmado.
- **¿Has olvidado tu contraseña?:** con el nombre de usuario o el email. Si la cuenta tiene el email confirmado, recibe un enlace (1 hora, un solo uso) para elegir una contraseña nueva; la respuesta es la misma exista o no la cuenta, para que nadie pueda averiguar qué usuarios hay. Al cambiarla se cierran las demás sesiones y queda iniciada la sesión. También sirve para que una cuenta creada con Google tenga contraseña.
- **Seguridad:** los enlaces se guardan solo como huella (`email_tokens`), con límite de intentos por dirección IP y por cuenta; la dirección se limpia de la barra en cuanto se abre el enlace.
- **Envío:** por Gmail (SMTP con STARTTLS en `smtp.gmail.com:587`) desde una cuenta de Gmail de CageInfo con una contraseña de aplicación. Los mensajes van en el idioma de la web (español, inglés o catalán). Si falta la configuración, las opciones no aparecen.

**Activarlo** (una vez):

1. Crear (o usar) una cuenta de Gmail para la web, por ejemplo `ufcinfo.web@gmail.com`.
2. En esa cuenta: «Gestionar tu cuenta de Google» › «Seguridad» › activar la **verificación en dos pasos**; después, en `myaccount.google.com/apppasswords`, crear una **contraseña de aplicación** (nombre: CageInfo). Google muestra 16 letras.
3. En Render (servicio ufcinfo › Environment), añadir `SMTP_USER` (la dirección de Gmail) y `SMTP_PASSWORD` (la contraseña de aplicación). Render reinicia el servicio.

Límite de Gmail: unos 500 mensajes al día. Con un dominio propio se puede cambiar el remitente más adelante sin tocar el resto.
