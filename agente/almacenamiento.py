"""Sube las imágenes a Cloudflare R2 para que Instagram las descargue desde una URL pública."""

import os
from pathlib import Path

VARIABLES = ("R2_ENDPOINT", "R2_BUCKET", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_PUBLIC_URL")


class AlmacenamientoError(Exception):
    pass


class R2:
    def __init__(self, cliente=None, entorno=os.environ):
        faltan = [v for v in VARIABLES if not entorno.get(v)]
        if faltan:
            raise AlmacenamientoError(f"Faltan en .env: {', '.join(faltan)}")
        self.bucket = entorno["R2_BUCKET"]
        self.publica = entorno["R2_PUBLIC_URL"].rstrip("/")
        if not self.publica.startswith("https://"):
            raise AlmacenamientoError("R2_PUBLIC_URL debe empezar por https://")
        if cliente is None:
            import boto3

            cliente = boto3.client(
                "s3",
                endpoint_url=entorno["R2_ENDPOINT"],
                aws_access_key_id=entorno["R2_ACCESS_KEY_ID"],
                aws_secret_access_key=entorno["R2_SECRET_ACCESS_KEY"],
                region_name="auto",
            )
        self.cliente = cliente

    def subir(self, archivo, clave):
        """Sube un JPEG y devuelve su URL pública."""
        try:
            with Path(archivo).open("rb") as f:
                self.cliente.put_object(Bucket=self.bucket, Key=clave, Body=f, ContentType="image/jpeg")
        except OSError:
            raise
        except Exception as e:  # errores de botocore: credenciales, bucket o endpoint mal escritos
            raise AlmacenamientoError(f"No se pudo subir a R2: {e}") from None
        return f"{self.publica}/{clave}"
