import { useEffect, useState } from 'react'

const API = '/api-pruebas'

export default function HistorialMovimientosPruebas() {
  const [movimientos, setMovimientos] = useState([])
  const [productos, setProductos] = useState([])
  const [filtro, setFiltro] = useState('TODOS')
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')

  async function cargarDatos(signal) {
    setCargando(true)
    setError('')

    try {
      const [respuestaMovimientos, respuestaProductos] =
        await Promise.all([
          fetch(`${API}/inventario/movimientos`, {
            signal,
            cache: 'no-store',
          }),
          fetch(`${API}/productos/`, {
            signal,
            cache: 'no-store',
          }),
        ])

      if (!respuestaMovimientos.ok ||
          !respuestaProductos.ok) {
        throw new Error('No se pudo consultar el ambiente de pruebas.')
      }

      const datosMovimientos = await respuestaMovimientos.json()
      const datosProductos = await respuestaProductos.json()

      if (!Array.isArray(datosMovimientos) ||
          !Array.isArray(datosProductos)) {
        throw new Error('Formato de respuesta inesperado.')
      }

      setMovimientos(datosMovimientos)
      setProductos(datosProductos)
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
    cargarDatos(controlador.signal)
    return () => controlador.abort()
  }, [])

  const nombres = new Map(
    productos.map((p) => [p.id, p.nombre])
  )

  const filtrados = movimientos.filter(
    (m) => filtro === 'TODOS' || m.tipo === filtro
  )

  function fechaLocal(valor) {
    if (!valor) return '-'
    const fecha = new Date(valor)
    return Number.isNaN(fecha.getTime())
      ? valor
      : fecha.toLocaleString('es-CL')
  }

  return (
    <section className="panel">
      <div className="panel-titulo">
        <h2>Historial de movimientos de pruebas</h2>
        <span>smartpos_test_db - Puerto 8001 - Solo lectura</span>
      </div>

      <div style={{
        display: 'flex',
        gap: 12,
        flexWrap: 'wrap',
        marginBottom: 20,
      }}>
        <select
          value={filtro}
          onChange={(e) => setFiltro(e.target.value)}
          style={{
            padding: 12,
            borderRadius: 8,
            border: '1px solid #d0d5dd',
          }}
        >
          <option value="TODOS">Todos los movimientos</option>
          <option value="ENTRADA">Entradas</option>
          <option value="SALIDA">Salidas</option>
        </select>

        <button
          type="button"
          disabled={cargando}
          onClick={() => cargarDatos()}
        >
          {cargando ? 'Actualizando...' : 'Actualizar historial'}
        </button>
      </div>

      {error && (
        <p role="alert" style={{ color: '#b42318' }}>
          {error}
        </p>
      )}

      <div className="tabla-contenedor">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Producto</th>
              <th>Tipo</th>
              <th>Cantidad</th>
              <th>Stock anterior</th>
              <th>Stock nuevo</th>
              <th>Motivo</th>
              <th>Fecha</th>
            </tr>
          </thead>
          <tbody>
            {cargando ? (
              <tr>
                <td colSpan={8}>Cargando movimientos...</td>
              </tr>
            ) : error ? (
              <tr>
                <td colSpan={8}>No se pudo cargar el historial.</td>
              </tr>
            ) : filtrados.length === 0 ? (
              <tr>
                <td colSpan={8}>No hay movimientos para mostrar.</td>
              </tr>
            ) : (
              filtrados.map((m) => (
                <tr key={m.id}>
                  <td>#{m.id}</td>
                  <td>{nombres.get(m.producto_id) || `Producto #${m.producto_id}`}</td>
                  <td>{m.tipo}</td>
                  <td>{m.cantidad}</td>
                  <td>{m.stock_anterior}</td>
                  <td>{m.stock_nuevo}</td>
                  <td>{m.motivo}</td>
                  <td>{fechaLocal(m.fecha)}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}
