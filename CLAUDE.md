# CLAUDE.md

Las instrucciones del proyecto están en `AGENTS.md`, que se importa aquí y es la **única fuente de verdad**. La misión completa está en `SPECS.md`.

@AGENTS.md

---

## Específico de Claude Code

Lo que sigue complementa `AGENTS.md`; no lo sustituye. Si cambia una convención general del proyecto, edita **`AGENTS.md`** (así sirve también a otros agentes), no este archivo.

### Al empezar cada sesión

1. Ejecuta `git pull`: el proyecto se trabaja desde varios ordenadores.
2. Comprueba la identidad de git **del repositorio**. En un clon nuevo, configúrala antes del primer commit:
   ```bash
   git config user.name "DeBilbao"
   git config user.email "33664199+DeBilbao@users.noreply.github.com"
   ```
   **No uses nunca la identidad global** (es de trabajo y el repositorio es público).
3. Mira en `SPECS.md` §7 y §12 en qué fase estamos y qué se ha decidido.

### Flujo de trabajo con git

- **Una rama por fase:** `fase-1-pipeline`, `fase-2-frontend`, `fase-3-mapa`, `fase-4-ux`, `fase-5-publicacion`. Los arreglos pequeños fuera de fase van en `fix/<tema>`.
- Haz commits pequeños y con sentido. **Mensajes en castellano**, en imperativo («Añade parseo de fechas del feed ES»), con el cuerpo explicando el porqué cuando no sea obvio.
- Antes de cada commit, los tests tienen que pasar.
- **Push:** solo cuando el usuario lo pida, o al cerrar una fase después de que dé el OK. Proponlo explícitamente al terminar cada sesión para que el trabajo quede sincronizado.
- **El merge a `main` lo decide el usuario.** Puedes abrir el PR con `gh pr create` si te lo pide, pero no lo fusiones tú.
- Nunca uses `push --force` sobre `main` sin permiso explícito.

### Entorno

- Se trabaja en **WSL** sobre `/mnt/c/...` y también en otros ordenadores. Usa rutas relativas al repositorio, nunca rutas absolutas de una máquina concreta.
- `.gitattributes` normaliza los saltos de línea a LF, excepto en las fixtures, que se guardan byte a byte con sus `\r\n` originales. **No las reformatees ni las "arregles":** el pipeline tiene que tolerarlas tal como llegan del Ayuntamiento.
- Usa `python3`. No crees entornos virtuales: el pipeline solo usa la librería estándar.
- Para servir la web en local, usa `python3 -m http.server 8000 -d site` en segundo plano. Al terminar, detén solo ese proceso.

### Verificación

- Pipeline: `python3 -m unittest discover -s pipeline/tests -v`.
- Web:
  - Si hay un navegador disponible como herramienta, úsalo para comprobar la interfaz a 360, 768 y 1440 px, en ES y en EU, en modo claro y en modo oscuro, y revisa la consola.
  - Si no hay navegador, dilo claramente y deja al usuario una lista breve de lo que tiene que comprobar a mano.
- Informa de los resultados tal cual: qué funciona, qué falla y qué no se ha podido comprobar.

### Comunicación

- Responde al usuario en **castellano**.
- Al cerrar cada fase:
  1. Resume lo hecho.
  2. Indica qué criterios de SPECS §8 se cumplen.
  3. Indica qué queda pendiente o qué dudas hay.
  4. Espera el OK antes de pasar a la siguiente fase.
- Si tomas una decisión que no estaba en SPECS, anótala en SPECS §12 en el mismo commit.
