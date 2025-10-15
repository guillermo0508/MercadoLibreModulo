# Usa una imagen base de Ubuntu 22.04

FROM ubuntu:22.04



# Establece variables de entorno para la codificación

ENV LANG C.UTF-8

ENV LC_ALL C.UTF-8



# Instala todas las dependencias del sistema operativo en un solo paso

# Esto incluye python, Node.js, npm, wkhtmltopdf y todas las librerías necesarias

RUN apt-get update && apt-get install -y --no-install-recommends \

python3-dev python3-pip build-essential \

libfreetype6-dev libx11-dev libxrender-dev \

libcairo2-dev pkg-config libtiff-dev libxft-dev libxt-dev \

libpng-dev libsm-dev libglu1-mesa-dev libpango1.0-dev libgdk-pixbuf2.0-dev \

git curl wget xfonts-75dpi fonts-dejavu-core \

libpq-dev libxml2-dev libxslt-dev libldap2-dev libsasl2-dev \

libjpeg-dev libjpeg-turbo8-dev liblcms2-dev \

libblas-dev libatlas-base-dev libwebp-dev \

libharfbuzz-dev libfribidi-dev libxcb1-dev \

libegl1-mesa libgl1-mesa-glx libglib2.0-0 \

libffi-dev libssl-dev zlib1g-dev xz-utils \

libboost-all-dev libopenblas-dev liblapack-dev \

nodejs npm \

wkhtmltopdf git\

&& npm install -g less less-plugin-clean-css \

&& apt-get clean && rm -rf /var/lib/apt/lists/*


RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-client \
 && rm -rf /var/lib/apt/lists/*

# 🧱 Instalar reportlab desde fuente (v3.6.12 con soporte _renderPM)

RUN pip install --upgrade pip

RUN pip uninstall -y reportlab \

&& pip install --no-cache-dir --no-binary :all: --force-reinstall reportlab==3.6.12



# 👤 Crea el usuario 'odoo'

RUN useradd -m -d /home/odoo -U -r -s /bin/bash odoo



# 🏗 Establece el directorio de trabajo

WORKDIR /mnt/odoo



# 📦 Instalar dependencias de Python

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt



# 🚀 Entrypoint

COPY entrypoint.sh /entrypoint.sh

RUN chmod +x /entrypoint.sh

# Instalar debugpy para la depuración
RUN pip install --no-cache-dir debugpy

# Define el punto de entrada y el usuario

ENTRYPOINT ["/entrypoint.sh"]

USER odoo