# utils.py
# UFULU SUIT v1.0 – Funciones auxiliares compartidas

def normalizar(texto):
    """
    Elimina tildes y convierte a mayúsculas para hacer
    comparaciones robustas (ej. DÍA -> DIA, Amapiano -> AMAPIANO).
    """
    if not texto:
        return ""
    texto = str(texto).upper()
    for tilde, sin_tilde in zip("ÁÉÍÓÚ", "AEIOU"):
        texto = texto.replace(tilde, sin_tilde)
    return texto.strip()
def ufulu_error_handler(tipo, valor, traceback):
    """Manejador global de excepciones no capturadas para UFULU."""
    import traceback as tb_mod
    print("="*60)
    print(f"[UFULU ERROR] {tipo.__name__}: {valor}")
    print("Traceback:")
    tb_mod.print_tb(traceback)
    print("="*60)
    from PyQt6.QtWidgets import QMessageBox
    try:
        app = __import__("PyQt6.QtWidgets").QtWidgets.QApplication.instance()
        if app:
            QMessageBox.critical(None, "UFULU ERROR",
                f"Error no capturado:\n{tipo.__name__}: {valor}\n\nRevisa la consola para mas detalles.")
    except:
        pass