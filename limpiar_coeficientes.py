import precios_compartidos

def limpiar_residuos_db():
    print("🧹 Limpiando valores residuales de inflación en la base de datos...")
    proveedores = precios_compartidos.reiniciar_porcentajes_proveedores()
    print(f"✅ Supabase actualizado. Se registraron cambios para {proveedores} proveedores.")

if __name__ == '__main__':
    limpiar_residuos_db()