import { useEffect, useState } from 'react'

const API_PRUEBAS = '/api-pruebas'

export default function MovimientoInventario() {
  const [productos, setProductos] = useState([])
  const [productoId, setProductoId] = useState('')
  const [tipo, setTipo] = useState('ENTRADA')
  const [cantidad, setCantidad] = useState('')
  const [motivo, setMotivo] = useState('')
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [guardando, setGuardando] = useState(false)
  const [resultado, setResultado] = useState(null)
  const [errorRegistro, setErrorRegistro] = useState('')

  useEffect(() => {
    const controlador = new AbortController()

    async function cargarProductos() {
      try {
        const respuesta = await fetch(
          `${API_PRUEBAS}/productos/`,
          { signal: controlador.signal }
        )

        if (!respuesta.ok) {
          throw new Error(`Error HTTP ${respuesta.status}`)
        }

        const datos = await respuesta.json()

        if (!Array.isArray(datos)) {
          throw new Error('Formato de productos no v?lido')
        }

        setProductos(datos.filter((p) => p.activo))
      } catch (e) {
        if (e.name !== 'AbortError') {
          setError(e.message)
        }
      } finally {
        if (!controlador.signal.aborted) {
          setCargando(false)
        }
      }
    }

    cargarProductos()

    return () => controlador.abort()
  }, [])

  const productoSeleccionado = productos.find(
    (p) => String(p.id) === productoId
  )

  const erroresFormulario = []

  if (!productoSeleccionado) {
    erroresFormulario.push('Selecciona un producto de pruebas.')
  }

  const cantidadNumero = Number(cantidad)

  if (
    cantidad === '' ||
    !Number.isSafeInteger(cantidadNumero) ||
    cantidadNumero <= 0
  ) {
    erroresFormulario.push('La cantidad debe ser un entero mayor que cero.')
  }

  if (
    tipo === 'SALIDA' &&
    productoSeleccionado &&
    Number.isSafeInteger(cantidadNumero) &&
    cantidadNumero > productoSeleccionado.stock_actual
  ) {
    erroresFormulario.push('La salida supera el stock disponible.')
  }

  if (motivo.trim().length < 1 || motivo.trim().length > 250) {
    erroresFormulario.push('Ingresa un motivo de 1 a 250 caracteres.')
  }

  async function registrarMovimiento() {
    if (guardando || cargando || error || erroresFormulario.length > 0) {
      return
    }

    setErrorRegistro('')
    setResultado(null)
    setGuardando(true)

    let envioIniciado = false

    try {
      const lectura = await fetch(
        `${API_PRUEBAS}/productos/${productoSeleccionado.id}`,
        { cache: 'no-store' }
      )

      if (!lectura.ok) {
        throw new Error('No fue posible verificar el stock actualizado.')
      }

      const actual = await lectura.json()

      if (
        actual.id !== productoSeleccionado.id ||
        actual.sku !== productoSeleccionado.sku ||
        !actual.activo
      ) {
        throw new Error('El producto cambi? o est? inactivo. Operaci?n cancelada.')
      }

      setProductos((anteriores) =>
        anteriores.map((p) => p.id === actual.id ? actual : p)
      )

      if (tipo === 'SALIDA' && cantidadNumero > actual.stock_actual) {
        throw new Error(
          `Stock insuficiente. Disponible: ${actual.stock_actual}.`
        )
      }

      const confirmado = window.confirm(
        `?Confirmas registrar este movimiento SOLO en smartpos_test_db?\\n\\n` +
        `Producto: ${actual.nombre}\\n` +
        `SKU: ${actual.sku}\\n` +
        `Tipo: ${tipo}\\n` +
        `Cantidad: ${cantidadNumero}\\n` +
        `Stock actual: ${actual.stock_actual}\\n` +
        `Motivo: ${motivo.trim()}\\n\\n` +
        'Esta operaci?n modificar? el inventario de PRUEBAS.'
      )

      if (!confirmado) return

      const datos = {
        producto_id: actual.id,
        tipo,
        cantidad: cantidadNumero,
        motivo: motivo.trim(),
      }

      envioIniciado = true

      const respuesta = await fetch(`${API_PRUEBAS}/inventario/movimientos`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(datos),
      })

      const respuestaDatos = await respuesta.json().catch(() => ({}))

      if (!respuesta.ok) {
        throw new Error(
          typeof respuestaDatos.detail === 'string'
            ? respuestaDatos.detail
            : `No se pudo registrar el movimiento (HTTP ${respuesta.status}).`
        )
      }

      setResultado(respuestaDatos)
      setCantidad('')
      setMotivo('')

      try {
        const consulta = await fetch(
          `${API_PRUEBAS}/productos/${actual.id}`,
          { cache: 'no-store' }
        )

        if (consulta.ok) {
          const actualizado = await consulta.json()
          setProductos((anteriores) =>
            anteriores.map((p) =>
              p.id === actualizado.id ? actualizado : p
            )
          )
        }
      } catch {
        // El movimiento ya fue confirmado.
        // No se vuelve a enviar el POST.
      }
    } catch (e) {
      setErrorRegistro(
        envioIniciado
          ? `${e.message} Si hubo un problema de conexi?n, verifica el historial antes de intentar nuevamente.`
          : e.message
      )
    } finally {
      setGuardando(false)
    }
  }

  const estiloCampo = {
    display: 'block',
    width: '100%',
    padding: 12,
    marginTop: 8,
    boxSizing: 'border-box',
  }

  return (
    <section className="panel">
      <div className="panel-titulo">
        <h2>Registrar movimiento de inventario</h2>
        <span>AMBIENTE DE PRUEBAS ? Puerto 8001</span>
      </div>

      <div style={{ display: 'grid', gap: 16, maxWidth: 600 }}>
        {error && (
          <p style={{ color: '#b42318' }}>
            No fue posible cargar productos: {error}
          </p>
        )}

        <label>
          Producto de pruebas
          <select
            value={productoId}
            onChange={(e) => setProductoId(e.target.value)}
            disabled={cargando || Boolean(error)}
            style={estiloCampo}
          >
            <option value="">
              {cargando
                ? 'Cargando productos...'
                : 'Selecciona un producto'}
            </option>

            {productos.map((p) => (
              <option key={p.id} value={String(p.id)}>
                {p.nombre} · {p.sku}
              </option>
            ))}
          </select>
        </label>

        {productoSeleccionado && (
          <div style={{
            padding: 16,
            background: '#f0fdf4',
            border: '1px solid #bbf7d0',
            borderRadius: 8,
            color: '#166534',
          }}>
            <strong>{productoSeleccionado.nombre}</strong>
            <p>SKU: {productoSeleccionado.sku}</p>
            <p>Stock actual: {productoSeleccionado.stock_actual}</p>
            <p>Stock mínimo: {productoSeleccionado.stock_minimo}</p>
          </div>
        )}

        <label>
          Tipo de movimiento
          <select
            value={tipo}
            onChange={(e) => setTipo(e.target.value)}
            style={estiloCampo}
          >
            <option value="ENTRADA">Entrada</option>
            <option value="SALIDA">Salida</option>
          </select>
        </label>

        <label>
          Cantidad
          <input
            type="number"
            min="1"
            step="1"
            value={cantidad}
            onChange={(e) => setCantidad(e.target.value)}
            placeholder="Cantidad de unidades"
            style={estiloCampo}
          />
        </label>

        <label>
          Motivo
          <textarea
            value={motivo}
            onChange={(e) => setMotivo(e.target.value)}
            maxLength={250}
            placeholder="Motivo del movimiento"
            rows={3}
            style={estiloCampo}
          />
        </label>

        {(productoId || cantidad || motivo) && erroresFormulario.length > 0 && (
          <div style={{
            padding: 12,
            border: '1px solid #fecdca',
            borderRadius: 8,
            color: '#b42318',
          }}>
            <strong>Revisa los siguientes campos:</strong>
            <ul>
              {erroresFormulario.map((mensaje) => (
                <li key={mensaje}>{mensaje}</li>
              ))}
            </ul>
          </div>
        )}

        {errorRegistro && (
          <p role="alert" style={{ color: '#b42318' }}>
            {errorRegistro}
          </p>
        )}

        {resultado && (
          <div role="status" style={{
            padding: 16,
            border: '1px solid #86efac',
            borderRadius: 8,
            background: '#f0fdf4',
            color: '#166534',
          }}>
            <strong>Movimiento registrado correctamente</strong>
            <p>ID del movimiento: {resultado.id}</p>
            <p>Stock anterior: {resultado.stock_anterior}</p>
            <p>Stock nuevo: {resultado.stock_nuevo}</p>
          </div>
        )}

        <button
          type="button"
          onClick={registrarMovimiento}
          disabled={
            guardando ||
            cargando ||
            Boolean(error) ||
            erroresFormulario.length > 0
          }
        >
          {guardando ? 'Procesando...' : 'Registrar movimiento'}
        </button>

        <p style={{ color: '#667085', fontSize: 13 }}>
          Los productos y movimientos se gestionan exclusivamente
          en smartpos_test_db (puerto 8001).
        </p>
      </div>
    </section>
  )
}
