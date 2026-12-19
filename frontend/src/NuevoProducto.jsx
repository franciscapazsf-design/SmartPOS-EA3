import { useState } from 'react'

// Solo ruta de pruebas: Vite la redirige al puerto 8001.
const API_PRUEBAS = '/api-pruebas'
const inicial = { sku: '', nombre: '', precio: '', stock_actual: '', stock_minimo: '0' }

export default function NuevoProducto({ alGuardar, alCancelar }) {
  const [formulario, setFormulario] = useState(inicial)
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState('')
  const [exito, setExito] = useState('')

  function cambiar(evento) {
    const { name, value } = evento.target
    setFormulario((anterior) => ({ ...anterior, [name]: value }))
  }

  async function guardar(evento) {
    evento.preventDefault()
    if (guardando) return
    setError('')
    setExito('')

    const sku = formulario.sku.trim()
    const nombre = formulario.nombre.trim()
    if (!sku || !nombre) return setError('SKU y nombre son obligatorios.')
    if (sku.length > 50 || nombre.length > 150) {
      return setError('SKU máximo 50 caracteres y nombre máximo 150.')
    }

    for (const campo of ['precio', 'stock_actual', 'stock_minimo']) {
      const valor = formulario[campo]
      if (valor.trim() === '' || !Number.isSafeInteger(Number(valor)) || Number(valor) < 0) {
        return setError('Precio y cantidades deben ser enteros no negativos.')
      }
    }
    if (Number(formulario.precio) === 0) return setError('El precio debe ser mayor que cero.')

    const datos = {
      sku, nombre,
      precio: Number(formulario.precio),
      stock_actual: Number(formulario.stock_actual),
      stock_minimo: Number(formulario.stock_minimo),
    }

    if (!window.confirm(
      `¿Crear el producto SOLO en smartpos_test_db (puerto 8001)?\n\nSKU: ${sku}\nNombre: ${nombre}\nPrecio: $${datos.precio}`
    )) return

    setGuardando(true)
    try {
      const respuesta = await fetch(`${API_PRUEBAS}/productos/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(datos),
      })
      const resultado = await respuesta.json()
      if (!respuesta.ok) {
        const detalle = resultado.detail
        throw new Error(typeof detalle === 'string' ? detalle : JSON.stringify(detalle ?? resultado))
      }
      setExito(`Producto ${resultado.nombre ?? nombre} creado correctamente en pruebas.`)
      setFormulario(inicial)
      alGuardar?.(resultado)
    } catch (e) {
      setError(`No se pudo crear el producto: ${e.message}`)
    } finally {
      setGuardando(false)
    }
  }

  const estiloCampo = {
    width: '100%', padding: 12, border: '1px solid #dce4ea',
    borderRadius: 10, fontSize: 14, boxSizing: 'border-box',
  }
  const campos = [
    { name: 'sku', label: 'SKU', type: 'text', placeholder: 'TEST-PROD-004' },
    { name: 'nombre', label: 'Nombre del producto', type: 'text', placeholder: 'Producto de prueba' },
    { name: 'precio', label: 'Precio (CLP)', type: 'number', placeholder: '3990' },
    { name: 'stock_actual', label: 'Stock actual', type: 'number', placeholder: '10' },
    { name: 'stock_minimo', label: 'Stock mínimo', type: 'number', placeholder: '2' },
  ]

  return (
    <section className="panel">
      <div className="panel-titulo">
        <div><h2>Nuevo producto</h2><span>Solo smartpos_test_db · Puerto 8001</span></div>
      </div>
      <form onSubmit={guardar}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 16 }}>
          {campos.map((campo) => (
            <label key={campo.name} style={{ display: 'flex', flexDirection: 'column', gap: 8, fontWeight: 600 }}>
              {campo.label}
              <input
                name={campo.name} type={campo.type} value={formulario[campo.name]}
                onChange={cambiar} placeholder={campo.placeholder}
                min={campo.type === 'number' ? 0 : undefined}
                step={campo.type === 'number' ? 1 : undefined}
                maxLength={campo.name === 'sku' ? 50 : campo.name === 'nombre' ? 150 : undefined}
                required={campo.name !== 'stock_minimo'} style={estiloCampo}
              />
            </label>
          ))}
        </div>
        {error && <p role="alert" style={{ color: '#b42318', marginTop: 16 }}>{error}</p>}
        {exito && <p role="status" style={{ color: '#087f5b', marginTop: 16 }}>{exito}</p>}
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginTop: 24 }}>
          <button type="submit" disabled={guardando} style={{ padding: '12px 20px', border: 'none', borderRadius: 10, background: '#153c49', color: 'white', fontWeight: 600, cursor: 'pointer' }}>
            {guardando ? 'Guardando...' : 'Guardar en pruebas'}
          </button>
          <button type="button" onClick={() => alCancelar?.()} style={{ padding: '12px 20px', border: '1px solid #dce4ea', borderRadius: 10, background: 'white', cursor: 'pointer' }}>
            Cancelar
          </button>
        </div>
      </form>
    </section>
  )
}
