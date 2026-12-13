"# HerrajesContable

## Precios compartidos e historial

Los productos, proveedores, costos, coeficientes y porcentajes de listas/tarjeta se
sincronizan desde Supabase. Cada PC conserva una copia SQLite como caché, pero las
pantallas de precios actualizan esa copia al detectar cambios en la base central.
Se necesita conexión a Supabase para consultar o modificar precios; si no está
disponible, la aplicación no debe usar precios locales potencialmente desactualizados.

Al iniciar, la aplicación crea las tablas de configuración e historial de precios
en el esquema `public`. La conexión configurada en `DATABASE_URL` debe tener permiso
para crear tablas, funciones y triggers. Todas las PCs deben usar la misma base
Supabase y tener instalada esta versión; la copia local se sincroniza con la nube
y los productos que ya no existen allí quedan inactivos.

En **Importar**, los porcentajes para importar reemplazan los porcentajes guardados
al cargar un Excel. Para modificar precios sin Excel, los campos de descuento e
incremento adicionales se aplican sobre los precios actuales y se acumulan: dos
incrementos sucesivos del 10% equivalen a un 21% en total. El botón sin Excel
también aplica el coeficiente indicado a todos los productos activos del proveedor.
Los campos adicionales vuelven a cero después de actualizar o cambiar de proveedor.

En **Productos**, **Porcentajes compartidos** permite cambiar las listas Particular
1/2 y el recargo de tarjeta para todas las PCs. **Historial / deshacer** muestra los
cambios persistentes hechos desde la aplicación y permite seleccionar un movimiento
para restaurar su estado anterior. Una reversión queda registrada como otro movimiento;
no se borra el historial. Los precios de presupuestos ya guardados permanecen congelados."
