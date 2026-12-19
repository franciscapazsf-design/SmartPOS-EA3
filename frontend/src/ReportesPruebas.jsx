import { useCallback, useEffect, useMemo, useState } from 'react'

const API = '/api-pruebas'

function pesos(valor) {
  return new Intl.NumberFormat('es-CL', {
    style: 'currency',
    currency: 'CLP',
    maximumFractionDigits: 0,
  }).format(valor || 0)
}

function fechaChile(fecha) {
  const d = new Date(fecha)
  if (Number.isNaN(d.getTime())) return null

  const partes = new Intl.DateTimeFormat('en-US', {
    timeZone: 'America/Santiago',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(d)

  const dato = (tipo) =>
    partes.find((p) => p.type === tipo)?.value

  return `${dato('year')}-${dato('month')}-${dato('day')}`
}

function fechaInicio(periodo) {
  if (periodo === 'TODO') return null

  const hoy = fechaChile(new Date())
  const [anio, mes, dia] = hoy.split('-').map(Number)
  const fecha = new Date(Date.UTC(anio, mes - 1, dia))
  fecha.setUTCDate(fecha.getUTCDate() - Number(periodo) + 1)

  return fecha.toISOString().slice(0, 10)
}

function fechaCorta(fecha) {
  const [anio, mes, dia] = fecha.split('-')
  return `${dia}/${mes}`
}

async function consultar(ruta, signal) {
  const respuesta = await fetch(`${API}${ruta}`, {
    signal,
    cache: 'no-store',
  })

  if (!respuesta.ok) {
    throw new Error(`${ruta}: HTTP ${respuesta.status}`)
  }

  return respuesta.json()
}

function Indicador({ titulo, valor, detalle }) {
  return (
    <div
      className="tarjeta"
      style={{
        backgroundColor: '#ffffff',
        color: '#0f172a',
        border: '1px solid #cbd5e1',
        borderRadius: '12px',
        padding: '18px',
        boxShadow: '0 2px 8px rgba(15, 23, 42, 0.06)',
      }}
    >
      <span
        style={{
          color: '#475569',
          fontSize: '14px',
          fontWeight: 600,
        }}
      >
        {titulo}
      </span>

      <h2
        style={{
          margin: '10px 0',
          color: '#0f172a',
          fontSize: '28px',
          fontWeight: 700,
        }}
      >
        {valor}
      </h2>

      <small
        style={{
          color: '#64748b',
          fontSize: '12px',
        }}
      >
        {detalle}
      </small>
    </div>
  )
}

export default function ReportesPruebas() {
  const [productos, setProductos] = useState(null)
  const [ventas, setVentas] = useState(null)
  const [movimientos, setMovimientos] = useState(null)
  const [alertas, setAlertas] = useState(null)
  const [detalles, setDetalles] = useState([])
  const [error, setError] = useState('')
  const [errorDetalles, setErrorDetalles] = useState('')
  const [cargando, setCargando] = useState(true)
  const [periodo, setPeriodo] = useState('30')

  const cargar = useCallback(async (signal) => {
    setCargando(true)
    setError('')
    setErrorDetalles('')

    try {
      const resultados = await Promise.all([
        consultar('/productos/', signal),
        consultar('/ventas/', signal),
        consultar('/inventario/movimientos', signal),
        consultar('/inventario/alertas', signal),
      ])

      const [listaProductos, listaVentas, listaMovimientos, datosAlertas] =
        resultados

      if (
        !Array.isArray(listaProductos) ||
        !Array.isArray(listaVentas) ||
        !Array.isArray(listaMovimientos) ||
        !Array.isArray(datosAlertas?.productos)
      ) {
        throw new Error('Una respuesta del backend tiene formato inesperado.')
      }

      if (signal?.aborted) return

      setProductos(listaProductos)
      setVentas(listaVentas)
      setMovimientos(listaMovimientos)
      setAlertas(datosAlertas)

      const pagadas = listaVentas.filter(
        (v) => v.estado === 'PAGADA'
      )

      const resultadosDetalle = await Promise.allSettled(
        pagadas.map((v) => consultar(`/ventas/${v.id}`, signal))
      )

      if (signal?.aborted) return

      const correctos = []
      let fallidos = 0

      resultadosDetalle.forEach((resultado, indice) => {
        if (resultado.status === 'fulfilled') {
          correctos.push(resultado.value)
        } else {
          fallidos += 1
        }
      })

      setDetalles(correctos)

      if (fallidos > 0) {
        setErrorDetalles(
          `${fallidos} detalle(s) de ventas no pudieron consultarse.`
        )
      }
    } catch (e) {
      if (e.name !== 'AbortError' && !signal?.aborted) {
        setError(e.message)
      }
    } finally {
      if (!signal?.aborted) setCargando(false)
    }
  }, [])

  useEffect(() => {
    const controlador = new AbortController()
    cargar(controlador.signal)
    return () => controlador.abort()
  }, [cargar])

  const datos = useMemo(() => {
    if (
      productos === null ||
      ventas === null ||
      movimientos === null ||
      alertas === null
    ) return null

    const inicio = fechaInicio(periodo)
    const hoy = fechaChile(new Date())

    const ventasPeriodo = ventas.filter((v) => {
      const fecha = fechaChile(v.fecha)
      return fecha &&
        (!inicio || fecha >= inicio) &&
        fecha <= hoy
    })

    const pagadas = ventasPeriodo.filter(
      (v) => v.estado === 'PAGADA'
    )

    const pendientes = ventasPeriodo.filter(
      (v) => v.estado === 'PENDIENTE'
    )

    const ingresos = pagadas.reduce(
      (suma, v) => suma + Number(v.total || 0), 0
    )

    const promedio = pagadas.length
      ? ingresos / pagadas.length
      : 0

    const ventasPorDia = {}

    pagadas.forEach((v) => {
      const dia = fechaChile(v.fecha)
      if (!dia) return

      if (!ventasPorDia[dia]) {
        ventasPorDia[dia] = { fecha: dia, total: 0, cantidad: 0 }
      }

      ventasPorDia[dia].total += Number(v.total || 0)
      ventasPorDia[dia].cantidad += 1
    })

    const grafico = Object.values(ventasPorDia)
      .sort((a, b) => a.fecha.localeCompare(b.fecha))

    const idsPagadas = new Set(pagadas.map((v) => v.id))

    const productosVendidos = {}

    detalles
      .filter((d) => idsPagadas.has(d.id))
      .forEach((venta) => {
        ;(venta.detalles || []).forEach((item) => {
          const id = item.producto_id

          if (!productosVendidos[id]) {
            productosVendidos[id] = {
              producto_id: id,
              cantidad: 0,
              ingresos: 0,
            }
          }

          productosVendidos[id].cantidad += Number(item.cantidad || 0)
          productosVendidos[id].ingresos += Number(item.subtotal || 0)
        })
      })

    const ranking = Object.values(productosVendidos)
      .map((item) => ({
        ...item,
        nombre: productos.find((p) => p.id === item.producto_id)?.nombre
          ?? `Producto #${item.producto_id}`,
      }))
      .sort((a, b) => b.cantidad - a.cantidad)

    const activos = productos.filter((p) => p.activo)
    const unidades = activos.reduce(
      (s, p) => s + Number(p.stock_actual || 0), 0
    )

    const valorizacion = activos.reduce(
      (s, p) => s + Number(p.stock_actual || 0) *
        Number(p.precio || 0), 0
    )

    const entradas = movimientos.filter((m) => m.tipo === 'ENTRADA')
    const salidas = movimientos.filter((m) => m.tipo === 'SALIDA')

    const movimientosPeriodo = movimientos.filter((m) => {
      const fecha = fechaChile(m.fecha)
      return fecha &&
        (!inicio || fecha >= inicio) &&
        fecha <= hoy
    })

    const maximo = Math.max(1, ...grafico.map((d) => d.total))

    return {
      ventasPeriodo,
      pagadas,
      pendientes,
      ingresos,
      promedio,
      grafico,
      maximo,
      ranking,
      activos,
      unidades,
      valorizacion,
      entradas,
      salidas,
      movimientosPeriodo,
      alertas,
    }
  }, [productos, ventas, movimientos, alertas, detalles, periodo])

  return (
    <>
      <div className="bienvenida">
        <div>
          <h2>Reportes comerciales de pruebas</h2>
          <p>
            Indicadores de ventas, productos e inventario.
          </p>
        </div>
        <span className="etiqueta-demo">
          SMARTPOS_TEST_DB - PUERTO 8001
        </span>
      </div>

      <section className="panel">
        <div className="panel-titulo">
          <div>
            <h2>Filtros del reporte</h2>
            <span>Período aplicado a ventas y movimientos</span>
          </div>
        </div>

        <div style={{
          display: 'flex',
          gap: 12,
          alignItems: 'center',
          flexWrap: 'wrap',
        }}>
          <select
            value={periodo}
            onChange={(e) => setPeriodo(e.target.value)}
            style={{ minWidth: 190 }}
          >
            <option value="7">Últimos 7 días</option>
            <option value="30">Últimos 30 días</option>
            <option value="TODO">Todo el historial</option>
          </select>

          <button
            type="button"
            disabled={cargando}
            onClick={() => cargar()}
          >
            {cargando ? 'Actualizando...' : 'Actualizar reportes'}
          </button>
        </div>

        {error && (
          <p role="alert" style={{ color: '#b42318' }}>
            No fue posible cargar los reportes: {error}
          </p>
        )}

        {errorDetalles && (
          <p style={{ color: '#b54708' }}>
            {errorDetalles} El ranking puede estar incompleto.
          </p>
        )}
      </section>

      {cargando && !datos && (
        <section className="panel">Cargando información de pruebas...</section>
      )}

      {datos && (
        <>
          <section className="indicadores">
            <Indicador
              titulo="Ingresos pagados"
              valor={pesos(datos.ingresos)}
              detalle={`${datos.pagadas.length} ventas pagadas`}
            />
            <Indicador
              titulo="Ventas pagadas"
              valor={datos.pagadas.length}
              detalle={`${datos.pendientes.length} pendientes`}
            />
            <Indicador
              titulo="Ticket promedio"
              valor={pesos(datos.promedio)}
              detalle="Por venta pagada"
            />
            <Indicador
              titulo="Alertas de stock"
              valor={datos.alertas.total_alertas}
              detalle="Productos bajo o en mínimo"
            />
          </section>

          <section className="panel">
            <div className="panel-titulo">
              <div>
                <h2>Ingresos por día</h2>
                <span>Solo ventas con estado PAGADA</span>
              </div>
            </div>

            {datos.grafico.length === 0 ? (
              <p>No hay ventas pagadas en el período seleccionado.</p>
            ) : (
              <div style={{
                display: 'flex',
                flexDirection: 'column',
                gap: 18,
              }}>
                {datos.grafico.map((d) => (
                  <div key={d.fecha}>
                    <div style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      gap: 12,
                      marginBottom: 7,
                    }}>
                      <strong>{fechaCorta(d.fecha)}</strong>
                      <span>{pesos(d.total)} - {d.cantidad} venta(s)</span>
                    </div>
                    <div style={{
                      height: 13,
                      background: '#e8edf2',
                      borderRadius: 8,
                      overflow: 'hidden',
                    }}>
                      <div style={{
                        height: '100%',
                        width: `${d.total / datos.maximo * 100}%`,
                        background: '#2b9c91',
                        borderRadius: 8,
                      }} />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="panel">
            <div className="panel-titulo">
              <div>
                <h2>Productos más vendidos</h2>
                <span>Unidades de ventas pagadas del período</span>
              </div>
            </div>

            {errorDetalles ? (
              <p>Ranking incompleto: revisa los detalles de las ventas.</p>
            ) : datos.ranking.length === 0 ? (
              <p>No hay productos vendidos en el período.</p>
            ) : (
              <div className="tabla-contenedor">
                <table>
                  <thead>
                    <tr>
                      <th>Producto</th>
                      <th>Unidades</th>
                      <th>Ingresos</th>
                    </tr>
                  </thead>
                  <tbody>
                    {datos.ranking.map((p) => (
                      <tr key={p.producto_id}>
                        <td>{p.nombre}</td>
                        <td>{p.cantidad}</td>
                        <td>{pesos(p.ingresos)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="panel">
            <div className="panel-titulo">
              <div>
                <h2>Resumen de inventario</h2>
                <span>Existencias y valorización actual</span>
              </div>
            </div>

            <section className="indicadores">
              <Indicador
                titulo="Productos activos"
                valor={datos.activos.length}
                detalle="Catálogo de pruebas"
              />
              <Indicador
                titulo="Unidades disponibles"
                valor={datos.unidades}
                detalle="Stock actual"
              />
              <Indicador
                titulo="Valorización"
                valor={pesos(datos.valorizacion)}
                detalle="Stock x precio actual"
              />
              <Indicador
                titulo="Movimientos del período"
                valor={datos.movimientosPeriodo.length}
                detalle="Entradas y salidas"
              />
            </section>

            <div className="tabla-contenedor">
              <table>
                <thead>
                  <tr>
                    <th>Tipo de movimiento</th>
                    <th>Registros históricos</th>
                    <th>Unidades</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>Entradas</td>
                    <td>{datos.entradas.length}</td>
                    <td>
                      {datos.entradas.reduce((s, m) => s + m.cantidad, 0)}
                    </td>
                  </tr>
                  <tr>
                    <td>Salidas</td>
                    <td>{datos.salidas.length}</td>
                    <td>
                      {datos.salidas.reduce((s, m) => s + m.cantidad, 0)}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>

          <section className="panel">
            <div className="panel-titulo">
              <div>
                <h2>Alertas de inventario</h2>
                <span>Productos que requieren atención</span>
              </div>
            </div>

            {datos.alertas.productos.length === 0 ? (
              <p>No hay alertas de stock.</p>
            ) : (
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
                    {datos.alertas.productos.map((a) => (
                      <tr key={a.producto_id}>
                        <td>{a.sku}</td>
                        <td>{a.nombre}</td>
                        <td>{a.stock_actual}</td>
                        <td>{a.stock_minimo}</td>
                        <td>
                          {a.estado === 'SIN_STOCK'
                            ? 'Sin stock'
                            : 'Stock bajo'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="panel">
            <div className="panel-titulo">
              <div>
                <h2>Detalle de ventas</h2>
                <span>Ventas del período seleccionado</span>
              </div>
            </div>

            {datos.ventasPeriodo.length === 0 ? (
              <p>No hay ventas en este período.</p>
            ) : (
              <div className="tabla-contenedor">
                <table>
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Fecha</th>
                      <th>Total</th>
                      <th>Estado</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[...datos.ventasPeriodo]
                      .sort((a, b) => b.id - a.id)
                      .map((v) => (
                        <tr key={v.id}>
                          <td>#{v.id}</td>
                          <td>{fechaCorta(fechaChile(v.fecha))}</td>
                          <td>{pesos(v.total)}</td>
                          <td>{v.estado}</td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}

      <p style={{
        fontSize: 12,
        color: '#667785',
        margin: '12px 0',
      }}>
        Fuente: smartpos_test_db - Puerto 8001 - Consultas GET.
        La valorización utiliza el precio actual del catálogo,
        no representa una valoraci?n contable.
      </p>
    </>
  )
}
