"""Agenda diaria dentro del panel: reemplaza al cron cuando el panel corre en la nube.

Corre los mismos comandos de «python -m agente» a las horas de Colombia. Se enciende y apaga desde el
panel (queda guardado en la base) y arranca apagada. Publicar solo saca lo que ya aprobaste.
"""

import json
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from agente.db import Base

RAIZ = Path(__file__).resolve().parent.parent
MARGEN = timedelta(hours=2)  # si el servidor se reinicia justo a la hora, la tarea igual corre
MAX_SALIDA = 4000


@dataclass(frozen=True)
class Tarea:
    clave: str
    nombre: str
    hora: int
    minuto: int = 0
    dia_semana: int | None = None  # 0 = lunes; None = todos los días
    limite_min: int = 20


TAREAS = [
    Tarea("diario", "Preparar los posts del día", 6, 0, limite_min=90),
    Tarea("alertas", "Alertas de la mañana", 6, 45, limite_min=5),
    Tarea("medir", "Medir resultados", 7, 0),
    Tarea("aprender", "Aprendizajes de la semana", 8, 0, dia_semana=0),
    Tarea("publicar", "Publicar lo aprobado", 18, 0),
    Tarea("alertas", "Alertas de la tarde", 18, 30, limite_min=5),
]
COMANDOS = {t.clave for t in TAREAS}


def _id(t: Tarea):
    return f"{t.clave}-{t.hora:02d}{t.minuto:02d}"


class Agenda:
    def __init__(self, db: Path, nicho: Path, salida: Path, zona="America/Bogota"):
        self.db, self.nicho, self.salida = db, nicho, salida
        self.zona = ZoneInfo(zona)
        self._candado = threading.Lock()
        self.corriendo: str | None = None
        self._hilo = None

    def _base(self):
        return Base(self.db)

    # Estado

    def activa(self):
        return self._base().ajuste("agenda_activa") == "1"

    def activar(self, valor: bool):
        self._base().guardar_ajuste("agenda_activa", "1" if valor else "0")

    def _ultimo(self, b, comando):
        texto = b.ajuste(f"agenda_ultimo:{comando}")
        return json.loads(texto) if texto else None

    def _programada(self, t: Tarea, ahora: datetime):
        """La vez más reciente que tocaba la tarea (hoy o antes), en hora local."""
        base = ahora.replace(hour=t.hora, minute=t.minuto, second=0, microsecond=0)
        for atras in range(8):
            cuando = base - timedelta(days=atras)
            if cuando <= ahora and (t.dia_semana is None or cuando.weekday() == t.dia_semana):
                return cuando
        return None

    def _proxima(self, t: Tarea, ahora: datetime):
        base = ahora.replace(hour=t.hora, minute=t.minuto, second=0, microsecond=0)
        for adelante in range(8):
            cuando = base + timedelta(days=adelante)
            if cuando > ahora and (t.dia_semana is None or cuando.weekday() == t.dia_semana):
                return cuando
        return None

    def estado(self):
        b = self._base()
        ahora = datetime.now(self.zona)
        return {
            "activa": b.ajuste("agenda_activa") == "1",
            "corriendo": self.corriendo,
            "tareas": [
                {
                    "id": _id(t),
                    "comando": t.clave,
                    "nombre": t.nombre,
                    "hora": f"{t.hora:02d}:{t.minuto:02d}",
                    "dias": "lunes" if t.dia_semana == 0 else "todos los días",
                    "proxima": self._proxima(t, ahora).isoformat(),
                }
                for t in TAREAS
            ],
            "ultimos": {c: self._ultimo(b, c) for c in sorted(COMANDOS)},
        }

    # Ejecución

    def correr(self, comando: str, limite_min: int = 20):
        """Corre «python -m agente <comando>» y guarda el resultado. Una tarea a la vez."""
        if comando not in COMANDOS:
            raise ValueError(f"Comando desconocido: {comando}")
        with self._candado:
            self.corriendo = comando
            inicio = datetime.now(self.zona)
            try:
                r = subprocess.run(
                    [sys.executable, "-m", "agente", "--db", str(self.db), "--nicho", str(self.nicho),
                     "--salida", str(self.salida), comando],
                    cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", timeout=limite_min * 60,
                )
                codigo, salida = r.returncode, (r.stdout + r.stderr).strip()
            except subprocess.TimeoutExpired:
                codigo, salida = -1, f"Se detuvo: pasó de {limite_min} minutos."
            except Exception as e:  # noqa: BLE001 - la agenda no se debe caer por una tarea
                codigo, salida = -1, f"No se pudo ejecutar: {e}"
            finally:
                self.corriendo = None
            resultado = {
                "inicio": inicio.isoformat(),
                "fin": datetime.now(self.zona).isoformat(),
                "codigo": codigo,
                "salida": salida[-MAX_SALIDA:],
            }
            self._base().guardar_ajuste(f"agenda_ultimo:{comando}", json.dumps(resultado, ensure_ascii=False))
            print(f"[agenda] {comando} terminó con código {codigo}\n{salida[-1500:]}", flush=True)
            return resultado

    def correr_en_fondo(self, comando: str):
        if self.corriendo:
            return False
        limite = max(t.limite_min for t in TAREAS if t.clave == comando)
        threading.Thread(target=self.correr, args=(comando, limite), daemon=True).start()
        return True

    def pendientes(self, ahora: datetime | None = None):
        """Tareas cuya hora llegó hace menos de MARGEN y que no han corrido desde entonces."""
        ahora = ahora or datetime.now(self.zona)
        b = self._base()
        if b.ajuste("agenda_activa") != "1":
            return []
        lista = []
        for t in TAREAS:
            cuando = self._programada(t, ahora)
            if not cuando or ahora - cuando > MARGEN:
                continue
            hecha = b.ajuste(f"agenda_hecha:{_id(t)}")
            if hecha != cuando.isoformat():
                lista.append((t, cuando))
        return lista

    def _ciclo(self):
        while True:
            try:
                for t, cuando in self.pendientes():
                    # Se marca antes de correr: si falla, no se repite en bucle; el error queda en el panel.
                    self._base().guardar_ajuste(f"agenda_hecha:{_id(t)}", cuando.isoformat())
                    self.correr(t.clave, t.limite_min)
            except Exception as e:  # noqa: BLE001
                print(f"[agenda] error: {e}", flush=True)
            time.sleep(30)

    def iniciar(self):
        if not self._hilo:
            self._hilo = threading.Thread(target=self._ciclo, daemon=True, name="agenda")
            self._hilo.start()
