# Instalación de Model_Viewer en otro ordenador (Windows, PowerShell)

Model_Viewer es una aplicación web local. Para funcionar necesita:

| Componente | Para qué |
|---|---|
| **XAMPP** (Apache + PHP 8.2) | Sirve la página y hace de puente con Python |
| **Python 3.12** con un entorno virtual `.venv` | PIB potencial, exportación a Excel y PDF, tests |
| **Git** | Descargar el proyecto desde GitHub |
| Un navegador moderno (Chrome, Edge o Firefox) | Usar la aplicación |

Plotly y KaTeX ya vienen incluidos en `web/vendor/`. No hace falta Node.js ni conexión a Internet una vez instalada.

## Dirección de la aplicación

Una vez instalada y con Apache en marcha (paso 4), la aplicación se abre en el navegador en:

> **http://localhost/Model_Viewer/**

Esa dirección redirige automáticamente a `http://localhost/Model_Viewer/web/`, que también se puede usar directamente.

| Página | Dirección |
|---|---|
| Aplicación | http://localhost/Model_Viewer/ |
| Manual de usuario | http://localhost/Model_Viewer/web/ayuda.html?doc=manual |
| Manual de test | http://localhost/Model_Viewer/web/ayuda.html?doc=test |
| Notas sobre el paper (erratas) | http://localhost/Model_Viewer/web/notas.html |
| Lista exhaustiva de errores | http://localhost/Model_Viewer/web/ayuda.html?doc=errores |
| Decisiones de modelización (D-xx) | http://localhost/Model_Viewer/web/ayuda.html?doc=decisiones |
| Errores del desarrollo | http://localhost/Model_Viewer/web/ayuda.html?doc=desarrollo |
| Prueba de paridad JS ↔ Python | http://localhost/Model_Viewer/web/tests/parity.html |

Si Apache usa otro puerto (por ejemplo, 8080; ver el paso 4), añádelo tras `localhost`: **http://localhost:8080/Model_Viewer/**.

La aplicación está pensada para un solo usuario y no tiene contraseña. Si el cortafuegos de Windows permite Apache en redes privadas, otros equipos de tu red local también podrían abrirla en `http://<IP-de-este-ordenador>/Model_Viewer/`. Para evitarlo, no concedas ese permiso al cortafuegos.

Todos los comandos se escriben en **PowerShell**. Los que llevan `winget` necesitan una PowerShell abierta **como administrador**: clic derecho en el menú Inicio → «Terminal (administrador)».

---

## 1. Instalar los programas

```powershell
winget install --id Git.Git -e
winget install --id Python.Python.3.12 -e
winget install --id ApacheFriends.Xampp.8.2 -e
```

Después, **cierra y vuelve a abrir PowerShell** para que reconozca los nuevos comandos. Comprueba que están instalados:

```powershell
git --version
py -3.12 --version
Test-Path C:\xampp\php\php.exe      # debe responder True
```

> **Sin `winget`.** Descarga los instaladores de git-scm.com, python.org (Python 3.12, marcando «Add python.exe to PATH») y apachefriends.org (XAMPP con PHP 8.2). Instala XAMPP en `C:\xampp`.

---

## 2. Descargar el proyecto

La aplicación debe estar dentro de `C:\xampp\htdocs`.

```powershell
git config --global core.autocrlf false     # conserva los finales de línea originales (lo exigen algunos tests)
cd C:\xampp\htdocs
git clone https://github.com/Edu41-coder/Model_Viewer.git
cd C:\xampp\htdocs\Model_Viewer
```

> Si el repositorio es privado, Git pedirá el usuario de GitHub y un **token personal** como contraseña.

---

## 3. Crear el entorno de Python e instalar los módulos

Desde `C:\xampp\htdocs\Model_Viewer`:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`requirements.txt` instala:
- **numpy y scipy:** cálculo.
- **openpyxl y xlrd:** Excel (.xlsx y .xls, este para importar datos; D-35).
- **reportlab y pillow:** PDF.
- **statsmodels y pandas:** filtro de Kalman.
- **pytest:** tests.

Tarda unos minutos.

**Paso imprescindible:** registra la carpeta del proyecto en el entorno. Apache ejecuta Python en modo aislado (`-I`), y sin este fichero no encuentra el motor (`engine`):

```powershell
(Get-Location).Path | Out-File -Encoding ascii .\.venv\Lib\site-packages\model_viewer.pth
Get-Content .\.venv\Lib\site-packages\model_viewer.pth     # debe mostrar C:\xampp\htdocs\Model_Viewer
```

> No hace falta activar el entorno (`Activate.ps1`): todos los comandos llaman directamente a `.\.venv\Scripts\python.exe`. Así se evita el bloqueo de scripts de PowerShell.

Comprueba que el motor funciona:

```powershell
'{"preset":"paper_open","shocks":{"ln_tt":-0.04}}' | .\.venv\Scripts\python.exe -I -m engine.cli solve
```

La respuesta debe empezar por `{"ok": true` e incluir `"gap": -0.0055…`.

---

## 4. Arrancar Apache

```powershell
C:\xampp\xampp-control.exe
```

En el panel de control de XAMPP, pulsa **Start** en la fila **Apache**. Si Windows pregunta por el cortafuegos, puedes **cancelar**: `localhost` funciona igual, y así nadie más de la red puede abrir la aplicación.

Abre la aplicación en el navegador:

```
http://localhost/Model_Viewer/
```

> **Puerto 80 ocupado.** Si Apache no arranca, suele ser porque otro programa usa el puerto 80 (Skype, IIS…). Ciérralo, o cambia `Listen 80` por `Listen 8080` en `C:\xampp\apache\conf\httpd.conf` y entra por `http://localhost:8080/Model_Viewer/`.

---

## 5. Comprobar la instalación

1. La página carga y se dibujan los gráficos. Esta parte no depende de Python.
2. Sección **PIB potencial** → vía C → **Calcular**. Debe dibujar el PIB observado y el potencial. Esta parte sí usa Python; el Kalman tarda unos segundos la primera vez.
3. En cualquier panel, **Exportar → Datos Excel (.xlsx)** descarga un fichero.
4. Pruebas automáticas de Python (opcional):
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -q
   ```
5. Pruebas del navegador (opcional). Abre estas páginas con Apache en marcha y espera el mensaje final:
   - `http://localhost/Model_Viewer/web/tests/parity.html` → «PARIDAD OK»
   - `http://localhost/Model_Viewer/web/tests/ui_catalog.html` → «CATALOGO OK» (tarda unos minutos)
6. Para un recorrido manual completo, abre el menú **«Ayuda ▾»** de la barra superior y elige **«Manual de test»**.

---

## 6. Problemas frecuentes

| Síntoma | Causa y solución |
|---|---|
| «No se encuentra el entorno Python (.venv\Scripts\python.exe)» | El entorno no está en la carpeta del proyecto. Repite el paso 3 desde `C:\xampp\htdocs\Model_Viewer`. |
| «El motor Python no devolvió una respuesta válida» | Falta `model_viewer.pth` o su ruta es otra (paso 3), o falló la instalación de algún módulo. Mira `C:\xampp\apache\logs\error.log`. |
| `py` no se reconoce | Cierra y abre PowerShell, o usa la ruta completa: `"$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"`. |
| La página muestra el código PHP o un listado de ficheros | Apache no está en marcha, o el proyecto no está dentro de `C:\xampp\htdocs`. |
| Error 403 en `engine/`, `data/`, `docs/`… | Es lo esperado: el `.htaccess` protege esas carpetas. |
| Faltan los Excel de Tanner o `tests/fixtures/bolivia_raw/` | Si no se subieron al repositorio, la aplicación funciona igual: las calibraciones ya están en `engine/calibrations/*.json`. Solo fallan los tests y herramientas que releen esas fuentes (`extract_calibration --check`, reconstrucción de los datos de Bolivia). |

---

## 7. Actualizar a una versión nueva

```powershell
cd C:\xampp\htdocs\Model_Viewer
git pull
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Si mueves la carpeta del proyecto a otro sitio, vuelve a crear `model_viewer.pth` (paso 3).

---

## Anexo: instalación en Linux

En Linux el equivalente es:
- **XAMPP:** instálalo en `/opt/lampp` y arráncalo con `sudo /opt/lampp/lampp start`.
- **Proyecto:** clónalo en `/opt/lampp/htdocs/Model_Viewer`.
- **Entorno de Python:**
  ```bash
  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
  pwd > .venv/lib/python3.12/site-packages/model_viewer.pth
  ```

Los detalles están en `CLAUDE.md`, sección «Entorno y comandos».
