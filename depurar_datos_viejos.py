import precios_compartidos

def limpiar_coeficientes_residuales():
    print("🧹 Depurando coeficientes de inflación antiguos...")
    proveedores = precios_compartidos.reiniciar_porcentajes_proveedores()
    print(f"✅ Supabase actualizado. Se registraron cambios para {proveedores} proveedores.")

if __name__ == '__main__':
    limpiar_coeficientes_residuales()