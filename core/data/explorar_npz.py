#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import numpy as np
from pathlib import Path

# ==========================================
# CAMBIA AQUÍ LA RUTA
# ==========================================
NPZ_FILE = r"C:\Users\PC\Documents\UFULU\data\features_africa.npz"

# ==========================================

npz_path = Path(NPZ_FILE)

if not npz_path.exists():
    print(f"\nERROR: No existe el archivo:\n{npz_path}")
    exit()

print("=" * 80)
print("LECTOR DE NPZ")
print("=" * 80)

data = np.load(npz_path, allow_pickle=True)

print(f"\nArchivo: {npz_path.name}")
print(f"Arrays encontrados ({len(data.files)}):\n")

for nombre in data.files:

    print("-" * 80)
    print(f"ARRAY : {nombre}")

    arr = data[nombre]

    print(f"Tipo    : {type(arr)}")
    print(f"Shape   : {arr.shape}")
    print(f"Dtype   : {arr.dtype}")

    if arr.ndim == 0:
        print(f"Valor   : {arr.item()}")
        continue

    print(f"Elementos: {arr.size}")

    # Arrays numéricos
    if np.issubdtype(arr.dtype, np.number):

        print(f"Mínimo  : {np.nanmin(arr)}")
        print(f"Máximo  : {np.nanmax(arr)}")
        print(f"Media   : {np.nanmean(arr)}")
        print(f"Std     : {np.nanstd(arr)}")

        n_nan = np.isnan(arr).sum()
        print(f"NaN     : {n_nan}")

    # Mostrar primeras filas/elementos
    print("\nPrimeros datos:")

    if arr.ndim == 1:
        print(arr[:10])

    elif arr.ndim == 2:
        filas = min(5, arr.shape[0])
        print(arr[:filas])

    else:
        print(arr.flat[:10])

print("\n" + "=" * 80)
print("FIN")
print("=" * 80)