import { useState } from 'react'

// Ruta local de Vite: el proxy dirige /api-pruebas exclusivamente a 127.0.0.1:8001.
const API_PRUEBAS = '/api-pruebas'

export default function EditarProducto({ producto, alGuardar, alCancelar }) {
  const [nombre, setNombre] = useState(producto.nombre)
  const [precio, setPrecio] = useState(String(producto.precio))
  const [stockMinimo, setStockMinimo] = useState(String(producto.stock_minimo))
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState('')
  const [exito, setExito] = useState('')

  async function guardar(evento) {
    evento.preventDefault()
    if (guardando) return
    setError('')
    setExito('')

    const limpio = nombre.trim()
    const nuevoPrecio = Number(precio)
    const nuevoMinimo = Number(stockMinimo)
    if (!limpio || limpio.length > 150) {
      setError('El nombre debe tener entre 1 y 150 caracteres.')
      return
    }
    if (precio.trim() === '' || !Number.isSafeInteger(nuevoPrecio) || nuevoPrecio <= 0) {
      setError('El precio debe ser un número entero mayor que cero.')
      return
    }
    if (stockMinimo.trim() === '' || !Number.isSafeInteger(nuevoMinimo) || nuevoMinimo < 0) {
      setError('El stock mínimo debe ser un entero igual o mayor que cero.')
      return
    }

    const datos = { nombre: limpio, precio: nuevoPrecio, stock_minimo: nuevoMinimo }
    const confirmado = window.confirm(
      `¿Guardar cambios SOLO en smartpos_test_db (puerto 8001)?\n\n` +
      `ID: ${producto.id}\nSKU: ${producto.sku}\n` +
      `Nombre: ${datos.nombre}\nPrecio: $${datos.precio}\n` +
      `Stock mínimo: ${datos.stock_minimo}\n\n` +
      'El SKU y el stock actual no se modificarán.'
    )
    if (!confirmado) return

    setGuardando(true)
    try {
      // Se comprueba que el producto de prueba aún sea el mismo antes del PUT.
      const lectura = await fetch(`${API_PRUEBAS}/productos/${producto.id}`)
      if (!lectura.ok) throw new Error(`No se pudo verificar el producto (HTTP ${lectura.status}).`)
      const actual = await lectura.json()
      if (actual.sku !== producto.sku) throw new Error('El SKU cambió. Edición cancelada.')

      const respuesta = await fetch(`${API_PRUEBAS}/productos/${producto.id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(datos),
      })
      const resultado = await respuesta.json().catch(() => ({}))
      if (!respuesta.ok) {
        const detalle = resultado.detail
        throw new Error(typeof detalle === 'string' ? detalle : `HTTP ${respuesta.status}`)
      }
      if (resultado.sku !== producto.sku || resultado.stock_actual !== actual.stock_actual) {
        throw new Error('Se detectó una diferencia inesperada en SKU o stock. Revisar el registro.')
      }
      setExito('Producto actualizado correctamente en la base de pruebas.')
      if (alGuardar) await alGuardar(resultado)
    } catch (e) {
      setError(`No se pudo confirmar la edición: ${e.message}. Revisa el producto antes de reintentar.`)
    } finally {
      setGuardando(false)
    }
  }

  const campo = {
    width: '100%', boxSizing: 'border-box', padding: 12,
    border: '1px solid #dce4ea', borderRadius: 10, fontSize: 14,
  }
  const boton = {
    padding: '12px 18px', border: 0, borderRadius: 10,
    background: '#153c49', color: '#fff', fontWeight: 600, cursor: 'pointer',
  }

  return (
    <section className="panel">
      <div className="panel-titulo">
        <div>
          <h2>Editar producto de pruebas</h2>
          <span>smartpos_test_db · Puerto 8001</span>
        </div>
      </div>
      <p style={{ marginBottom: 16 }}>
        <strong>ID:</strong> {producto.id} · <strong>SKU:</strong> {producto.sku} ·{' '}
        <strong>Stock actual:</strong> {producto.stock_actual} (solo lectura)
      </p>
      <form onSubmit={guardar}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 16 }}>
          <label style={{ display: 'grid', gap: 8 }}>
            Nombre
            <input style={campo} value={nombre} onChange={(e) => setNombre(e.target.value)} maxLength={150} required />
          </label>
          <label style={{ display: 'grid', gap: 8 }}>
            Precio (CLP)
            <input style={campo} type="number" min="1" step="1" value={precio} onChange={(e) => setPrecio(e.target.value)} required />
          </label>
          <label style={{ display: 'grid', gap: 8 }}>
            Stock mínimo
            <input style={campo} type="number" min="0" step="1" value={stockMinimo} onChange={(e) => setStockMinimo(e.target.value)} required />
          </label>
        </div>
        {error && <p role="alert" style={{ color: '#b42318', marginTop: 16 }}>{error}</p>}
        {exito && <p role="status" style={{ color: '#087f5b', marginTop: 16 }}>{exito}</p>}
        <div style={{ display: 'flex', gap: 12, marginTop: 20, flexWrap: 'wrap' }}>
          <button type="submit" style={boton} disabled={guardando}>
            {guardando ? 'Guardando...' : 'Guardar cambios en pruebas'}
          </button>
          <button type="button" style={{ ...boton, background: '#e8eef0', color: '#153c49' }} onClick={alCancelar} disabled={guardando}>
            Cancelar
          </button>
        </div>
      </form>
    </section>
  )
}
