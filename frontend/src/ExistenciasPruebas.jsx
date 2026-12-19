import { useEffect, useState } from 'react'

const API_PRUEBAS = '/api-pruebas'

export default function ExistenciasPruebas() {
  const [productos, setProductos] = useState([])
  const [busqueda, setBusqueda] = useState('')
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')

  async function cargarProductos(signal) {
    setCargando(true)
    setError('')

    try {
      const respuesta = await fetch(
        `${API_PRUEBAS}/productos/`,
        { signal, cache: 'no-store' }
      )

      if (!respuesta.ok) {
        throw new Error(`HTTP ${respuesta.status}`)
      }

      const datos = await respuesta.json()

      if (!Array.isArray(datos)) {
        throw new Error('Respuesta de productos no v?lida.')
      }

      setProductos(datos.filter((p) => p.activo))
    } catch (e) {
      if (e.name !== 'AbortError') {
        setError(e.message)
      }
    } finally {
      if (!signal?.aborted) {
        setCargando(false)
      }
    }
  }

  useEffect(() => {
    const controlador = new AbortController()
    cargarProductos(controlador.signal)
    return () => controlador.abort()
  }, [])

  const filtrados = productos.filter((p) => {
    const texto = busqueda.toLowerCase().trim()
    return (
      p.nombre.toLowerCase().includes(texto) ||
      p.sku.toLowerCase().includes(texto)
    )
  })

  function estado(p) {
    if (p.stock_actual === 0) return 'Sin stock'
    if (p.stock_actual <= p.stock_minimo) return 'Stock bajo'
    return 'Disponible'
  }

  return (
    <section className="panel">
      <div className="panel-titulo">
        <h2>Existencias del ambiente de pruebas</h2>
        <span>smartpos_test_db · Puerto 8001 · Solo lectura</span>
      </div>

      <div style={{
        display: 'flex',
        gap: 12,
        flexWrap: 'wrap',
        marginBottom: 20,
      }}>
        <input
          value={busqueda}
          onChange={(e) => setBusqueda(e.target.value)}
          placeholder="Buscar producto o SKU de pruebas..."
          style={{
            flex: '1 1 240px',
            padding: 12,
            borderRadius: 8,
            border: '1px solid #d0d5dd',
          }}
        />

        <button
          type="button"
          onClick={() => cargarProductos()}
          disabled={cargando}
        >
          {cargando ? 'Actualizando...' : 'Actualizar pruebas'}
        </button>
      </div>

      {error && (
        <p role="alert" style={{ color: '#b42318' }}>
          No se pudieron cargar las existencias: {error}
        </p>
      )}

      <div className="tabla-contenedor">
        <table>
          <thead>
            <tr>
              <th>SKU</th>
              <th>Producto</th>
              <th>Stock actual</th>
              <th>Stock mínimo</th>
              <th>Estado</th>
            </tr>
          </thead>
          <tbody>
            {cargando ? (
              <tr>
                <td colSpan={5}>Cargando existencias de pruebas...</td>
              </tr>
            ) : error ? (
              <tr>
                <td colSpan={5}>No se pudo consultar el ambiente de pruebas.</td>
              </tr>
            ) : filtrados.length === 0 ? (
              <tr>
                <td colSpan={5}>No se encontraron productos.</td>
              </tr>
            ) : (
              filtrados.map((p) => (
                <tr key={p.id}>
                  <td>{p.sku}</td>
                  <td><strong>{p.nombre}</strong></td>
                  <td>{p.stock_actual}</td>
                  <td>{p.stock_minimo}</td>
                  <td>{estado(p)}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}
