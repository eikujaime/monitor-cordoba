# Córdoba hoy

Tablero web con noticias locales, clima y focos de calor de la provincia de Córdoba. Se actualiza solo cada 30 minutos y se publica gratis en GitHub Pages.

## Cómo funciona

```
GitHub Actions (cada 30 min)
  └─ scripts/fetch_data.py  →  junta datos y crea site/data.json
       └─ site/index.html lee data.json y lo muestra
            └─ GitHub Pages publica la carpeta site/
```

| Carpeta o archivo | Para qué sirve |
|---|---|
| `scripts/fetch_data.py` | Pide los datos a cada fuente y genera `data.json` |
| `site/index.html` | La página que ve la gente |
| `.github/workflows/actualizar.yml` | Le dice a GitHub que ejecute todo cada 30 minutos |
| `requirements.txt` | Librerías de Python que usa el script |

## Fuentes de datos

- **Clima:** Open-Meteo (gratis, sin clave).
- **Noticias:** Google News RSS, con consultas por medio (La Voz, Cadena 3, El Doce, Cba24n). Solo se muestran titular, medio y enlace.
- **Focos de calor:** NASA FIRMS (gratis, necesita una clave que se pide por mail).

## Publicarlo paso a paso

### 1. Cuenta en GitHub
Si no tenés, creala en https://github.com/signup.

### 2. Crear el repositorio
1. Tocá el **+** arriba a la derecha → **New repository**.
2. Nombre: `monitor-cordoba` (o el que quieras).
3. Dejalo en **Public**. GitHub Pages gratis requiere que sea público.
4. Tocá **Create repository**.

### 3. Subir los archivos
1. Descomprimí el ZIP en tu computadora.
2. En el repositorio nuevo, tocá **uploading an existing file**.
3. Arrastrá **todo el contenido** de la carpeta descomprimida (incluidas las carpetas `scripts`, `site` y `.github`) y tocá **Commit changes**.

> **Ojo con la carpeta `.github`:** en Windows y Mac las carpetas que empiezan con punto pueden estar ocultas. Si no te aparece para arrastrar, hacelo a mano: en el repositorio tocá **Add file → Create new file**, escribí como nombre `.github/workflows/actualizar.yml` (al escribir las barras `/` se crean las carpetas), pegá el contenido del archivo y tocá **Commit changes**.

### 4. Activar GitHub Pages
1. En el repositorio: **Settings → Pages**.
2. En **Source** elegí **GitHub Actions**.

### 5. Ejecutar por primera vez
1. Pestaña **Actions**. Si GitHub pregunta si querés habilitar los workflows, aceptá.
2. Elegí **Actualizar y publicar** en la lista de la izquierda.
3. Tocá **Run workflow → Run workflow**.
4. Esperá 1 o 2 minutos hasta que aparezca el tilde verde.

Tu tablero queda en: `https://TU-USUARIO.github.io/monitor-cordoba/`

### 6. (Opcional) Activar los focos de calor
Sin este paso el tablero funciona igual, pero el mapa no muestra focos.

1. Pedí la clave gratis en https://firms.modaps.eosdis.nasa.gov/api/map_key/ (te la mandan por mail).
2. En tu repositorio: **Settings → Secrets and variables → Actions → New repository secret**.
3. Nombre: `FIRMS_MAP_KEY`. Valor: la clave que te llegó. Tocá **Add secret**.
4. Volvé a **Actions** y ejecutá **Run workflow** de nuevo.

## Probarlo en tu computadora

Necesitás Python 3.10 o más nuevo.

```bash
pip install -r requirements.txt
python scripts/fetch_data.py          # crea site/data.json
cd site
python -m http.server 8000            # abrí http://localhost:8000
```

Para probar los focos de calor en local:

```bash
# Mac / Linux
FIRMS_MAP_KEY=tu_clave python scripts/fetch_data.py

# Windows (PowerShell)
$env:FIRMS_MAP_KEY="tu_clave"; python scripts/fetch_data.py
```

## Personalizarlo

Todo lo que conviene tocar está al principio de `scripts/fetch_data.py`:

- `NEWS_QUERIES`: sumá o sacá medios. Ejemplo: `"site:lavozdesanjusto.com.ar when:2d"`.
- `LAT`, `LON`: punto del clima (hoy es la ciudad de Córdoba).
- `FIRE_DAYS`: cuántos días hacia atrás mirar focos de calor (de 1 a 5).

## Si algo no anda

- **La página dice "No pudimos cargar los datos":** esperá a que termine la primera ejecución en **Actions**, o revisá que en **Settings → Pages** el origen sea **GitHub Actions**.
- **Una ejecución sale en rojo:** entrá a esa ejecución, abrí el paso que falló y leé el mensaje. Si falla una sola fuente, el tablero sigue mostrando el último dato disponible y avisa.
- **No aparecen focos de calor:** revisá que el secreto se llame exactamente `FIRMS_MAP_KEY`.
- **Dejó de actualizarse:** GitHub puede pausar las tareas programadas de repositorios sin actividad. Se reactiva desde la pestaña **Actions**.

## Licencia y créditos

Proyecto inspirado en [World Monitor](https://github.com/koala73/worldmonitor), pero con código propio y mucho más simple. Datos: Open-Meteo, NASA FIRMS, Google News y los medios citados. Mapa: © OpenStreetMap, © CARTO.
