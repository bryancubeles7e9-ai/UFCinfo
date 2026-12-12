# Estreno en cageinfo.com

**Cuándo:** viernes 15 de enero de 2027 a las 20:00 (hora de España).

**Cómo funciona.** El día del estreno no hay que pulsar nada. A las 20:00 el servidor cambia solo, sin publicar ni reiniciar:

- **cageinfo.com** deja de mostrar «Muy pronto» y pasa a ser la web.
- Cualquier página de **ufcinfo.onrender.com**, y también de **www.cageinfo.com**, redirige para siempre (301) a la misma página de cageinfo.com. Las visitas y Google pasan a la dirección nueva sin perder nada.
- Los correos (verificar la cuenta, recuperar la contraseña), «Continuar con Google», los enlaces para compartir, el mapa del sitio y los robots nuevos usan cageinfo.com.
- La dirección antigua sigue respondiendo a la API. El robot del VPS, las comprobaciones de GitHub, cron-job.org y las copias de seguridad siguen funcionando aunque no se cambien.

El cambio lo deciden tres variables del servicio `ufcinfo` en Render: `OCTAGON_LAUNCH_ORIGIN`, `LAUNCH_AT` y `COMING_SOON_HOSTS`. El código está en `server.py` (`launched()`) y lo comprueba `test_the_site_moves_to_the_new_domain_by_itself_at_launch`.

## Antes del estreno

Hazlo con calma, en los días previos: por ejemplo, entre el 8 y el 12 de enero, **nunca en un día de velada**. Cambiar las variables de Render reinicia la web un minuto.

1. **Google («Continuar con Google»).** En Google Cloud Console → *APIs y servicios* → *Credenciales* → tu cliente OAuth:
   - en **URI de redireccionamiento autorizados**, añade `https://cageinfo.com/api/auth/google/callback`;
   - en **Orígenes de JavaScript autorizados**, añade `https://cageinfo.com`;
   - no borres las de `ufcinfo.onrender.com`.

   Si te lo olvidas, después del estreno Google responderá `redirect_uri_mismatch`.

2. **Variables del servicio `ufcinfo` en Render** (*Environment*):
   - `OCTAGON_LAUNCH_ORIGIN` = `https://cageinfo.com`
   - `LAUNCH_AT` = `2027-01-15 20:00`
   - `COMING_SOON_HOSTS` = `cageinfo.com,www.cageinfo.com`

   No cambies `OCTAGON_PUBLIC_ORIGIN` ni nada más. Hasta las 20:00 del día 15 todo sigue igual que ahora.

3. **Pasar el dominio de la página «Muy pronto» a la web.** Ahora cageinfo.com lo sirve el servicio estático `cageinfo`. Hay que dárselo al servicio `ufcinfo`, que ya sabe mostrar la cuenta atrás:
   1. Render → `cageinfo` → *Settings* → *Custom Domains*: borra `cageinfo.com` y `www.cageinfo.com`.
   2. Render → `ufcinfo` → *Settings* → *Custom Domains* → *Add Custom Domain*: añade `cageinfo.com` y después `www.cageinfo.com`.
   3. Cloudflare → *DNS*: Render indicará el destino nuevo de los dos registros, que será `ufcinfo.onrender.com`. Cámbialo y deja la nube **gris** (*DNS only*).
   4. Espera a que Render marque los dos dominios como *Verified* y con certificado. Abre cageinfo.com: debe salir la misma cuenta atrás de antes.

   Durante unos minutos cageinfo.com puede no cargar mientras cambia el DNS. Como todavía no es la web real, no afecta a nadie.

4. **Google Search Console.**
   - Añade la propiedad de **dominio** `cageinfo.com`, verificándola con el registro TXT que te da Google en Cloudflare.
   - Comprueba que también tienes verificada la propiedad `https://ufcinfo.onrender.com/`. Si no la tienes, la variable `GOOGLE_SITE_VERIFICATION` de Render pone la etiqueta de verificación en la web.

5. **Pide a Claude que lo compruebe.** Hay que confirmar:
   - que las tres variables están bien puestas;
   - que cageinfo.com muestra la cuenta atrás servida por `ufcinfo`;
   - que las pruebas pasan.

## El día 15 a partir de las 20:00

1. Abre **cageinfo.com**: tiene que salir la web, no la cuenta atrás.
2. Abre **ufcinfo.onrender.com/luchadores/ilia-topuria**: tiene que llevarte a cageinfo.com/luchadores/ilia-topuria.
3. GitHub → *Actions* → **Comprobar la web publicada** → *Run workflow* con `https://cageinfo.com`. En `redirect_uri` debe salir `https://cageinfo.com/api/auth/google/callback`, sin ningún error de Google.
4. Entra en tu cuenta en cageinfo.com. Las sesiones abiertas en la dirección antigua no pasan a la nueva: cada persona vuelve a iniciar sesión una vez. Cuentas, favoritos y Pick'em siguen intactos.

**Si algo va mal:** en Render, borra `OCTAGON_LAUNCH_ORIGIN`. Al reiniciarse (un minuto), todo vuelve a ser como antes del estreno.

## Después del estreno (la semana siguiente)

- **Search Console.** En la propiedad antigua (`ufcinfo.onrender.com`) usa *Configuración* → **Cambio de dirección** hacia `cageinfo.com`. En la nueva, envía el mapa del sitio `https://cageinfo.com/sitemap.xml`.
- **cron-job.org.** Cambia la tarea «Web y base de datos (cada 15 min)» a `https://cageinfo.com/api/health/full`.
- **Render.** El servicio estático `cageinfo` ya no sirve para nada: se puede suspender.
- **Claude.** Pídele que actualice el README, los textos que aún dicen ufcinfo.onrender.com y los workflows de GitHub a la dirección nueva. Funcionan igual con la antigua, pero así queda todo ordenado.
