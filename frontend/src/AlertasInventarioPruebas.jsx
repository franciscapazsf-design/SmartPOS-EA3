import { useEffect, useState } from 'react'

const API = '/api-pruebas'

export default function AlertasInventarioPruebas() {
  const [alertas, setAlertas] = useState(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')

  async function cargarAlertas(signal) {
    setCargando(true)
    setError('')

    try {
      const respuesta = await fetch(
        `${API}/inventario/alertas`,
        { signal, cache: 'no-store' }
      )

      if (!respuesta.ok) {
        throw new Error(`HTTP ${respuesta.status}`)
      }

      const datos = await respuesta.json()

      if (!Array.isArray(datos.productos)) {
        throw new Error('Formato de alertas inesperado.')
      }

      if (!signal?.aborted) {
        setAlertas(datos)
      }
    } catch (e) {
      if (e.name !== 'AbortError') {
        setError(e.message)
        setAlertas(null)
      }
    } finally {
      if (!signal?.aborted) {
        setCargando(false)
      }
    }
  }

  useEffect(() => {
    const controlador = new AbortController()
    cargarAlertas(controlador.signal)
    return () => controlador.abort()
  }, [])

  return (
    <section className="panel">
      <div className="panel-titulo">
        <h2>Alertas de inventario de pruebas</h2>
        <span>smartpos_test_db - Puerto 8001 - Solo lectura</span>
      </div>

      <div style={{ marginBottom: 20 }}>
        <button
          type="button"
          disabled={cargando}
          onClick={() => cargarAlertas()}
        >
          {cargando ? 'Actualizando...' : 'Actualizar alertas'}
        </button>
      </div>

      {error && (
        <p role="alert" style={{ color: '#b42318' }}>
          {error}
        </p>
      )}

      {!cargando && !error && alertas && (
        <p>
          <strong>Total de alertas: {alertas.productos.length}</strong>
        </p>
      )}

      <div className="tabla-contenedor">
        <table>
          <thead>
            <tr>
              <th>SKU</th>
              <th>Producto</th>
              <th>Stock actual</th>
              <th>Stock m?nimo</th>
              <th>Estado</th>
            </tr>
          </thead>
          <tbody>
            {cargando ? (
              <tr>
                <td colSpan={5}>Cargando alertas...</td>
              </tr>
            ) : error ? (
              <tr>
                <td colSpan={5}>No se pudieron cargar las alertas.</td>
              </tr>
            ) : alertas?.productos.length === 0 ? (
              <tr>
                <td colSpan={5}>No hay alertas de stock.</td>
              </tr>
            ) : (
              alertas?.productos.map((a) => (
                <tr key={a.producto_id}>
                  <td>{a.sku}</td>
                  <td><strong>{a.nombre}</strong></td>
                  <td>{a.stock_actual}</td>
                  <td>{a.stock_minimo}</td>
                  <td>
                    <strong style={{
                      color: a.estado === 'SIN_STOCK'
                        ? '#b42318'
                        : '#b54708'
                    }}>
                      {a.estado === 'SIN_STOCK'
                        ? 'Sin stock'
                        : 'Stock bajo'}
                    </strong>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}
