
import { useEffect, useState } from 'react'
import ReportesPruebas from './ReportesPruebas'
import SeguimientoPagos from './SeguimientoPagos'
import ResumenPagosDashboard from './ResumenPagosDashboard'
import IntegracionGetnet from './IntegracionGetnet'
import IndicadoresValidacionDashboard from './IndicadoresValidacionDashboard'
import './App.css'
import NuevoProducto from './NuevoProducto'
import EditarProducto from './EditarProducto'
import MovimientoInventario from './MovimientoInventario'
import ExistenciasPruebas from './ExistenciasPruebas'
import HistorialMovimientosPruebas from './HistorialMovimientosPruebas'
import AlertasInventarioPruebas from './AlertasInventarioPruebas'

const API_URL = 'http://127.0.0.1:8000'
const ZONA = 'America/Santiago'

const menu = [
  { id: 'dashboard', nombre: 'Dashboard', icono: '📊' },
  { id: 'productos', nombre: 'Productos', icono: '📦' },
  { id: 'inventario', nombre: 'Inventario', icono: '🗂️' },
  { id: 'ventas', nombre: 'Ventas', icono: '🛒' },
  { id: 'pagos', nombre: 'Pagos', icono: '💳' },
  { id: 'integracion', nombre: 'Integración C2C', icono: '🔌' },
  { id: 'reportes', nombre: 'Reportes', icono: '📈' },
]

function pesos(valor) {
  return new Intl.NumberFormat('es-CL', {
    style: 'currency',
    currency: 'CLP',
    maximumFractionDigits: 0,
  }).format(valor)
}

function fechaChile(fecha) {
  const d = new Date(fecha)
  if (Number.isNaN(d.getTime())) return null

  const partes = new Intl.DateTimeFormat('en-US', {
    timeZone: ZONA,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(d)

  const dato = (tipo) =>
    partes.find((p) => p.type === tipo)?.value

  return `${dato('year')}-${dato('month')}-${dato('day')}`
}

function fechaCompleta(fecha) {
  const d = new Date(fecha)
  if (Number.isNaN(d.getTime())) return 'Fecha no disponible'

  return new Intl.DateTimeFormat('es-CL', {
    timeZone: ZONA,
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(d)
}

function fechaCorta(fecha) {
  if (!fecha) return '—'
  const [anio, mes, dia] = fecha.split('-')
  return `${dia}/${mes}`
}

function fechaHaceDias(dias) {
  const d = new Date()
  d.setUTCDate(d.getUTCDate() - dias)
  return fechaChile(d)
}

function App() {
  const [seccion, setSeccion] = useState('dashboard')
  const [backend, setBackend] = useState('Verificando...')

  const [productos, setProductos] = useState(null)
  const [alertas, setAlertas] = useState(null)
  const [ventas, setVentas] = useState(null)
  const [movimientos, setMovimientos] = useState(null)

  const [mostrarNuevoProducto, setMostrarNuevoProducto] = useState(false)
  const [productoEditando, setProductoEditando] = useState(null)
  const [productosPrueba, setProductosPrueba] = useState(null)
  const [mostrarCatalogoPrueba, setMostrarCatalogoPrueba] = useState(false)
  const [errorProductosPrueba, setErrorProductosPrueba] = useState('')
  const [busquedaProducto, setBusquedaProducto] = useState('')
  const [busquedaInventario, setBusquedaInventario] = useState('')
  const [busquedaVenta, setBusquedaVenta] = useState('')

  const [filtroMovimientos, setFiltroMovimientos] = useState('TODOS')
  const [filtroVentas, setFiltroVentas] = useState('TODAS')
  const [periodoReporte, setPeriodoReporte] = useState('30')

  const [detalleVenta, setDetalleVenta] = useState(null)
  const [idDetalle, setIdDetalle] = useState(null)
  const [cargandoDetalle, setCargandoDetalle] = useState(false)
  const [errorDetalle, setErrorDetalle] = useState('')

  const [actualizando, setActualizando] = useState(false)
  const [error, setError] = useState('')

  async function consultar(ruta, signal) {
    const respuesta = await fetch(
      `${API_URL}${ruta}`,
      signal ? { signal } : {}
    )

    if (!respuesta.ok) {
      throw new Error(`Error HTTP ${respuesta.status}`)
    }

    return respuesta.json()
  }

  async function cargarProductosPrueba() {
    setErrorProductosPrueba('')
    try {
      const respuesta = await fetch('/api-pruebas/productos/')
      if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`)
      const datos = await respuesta.json()
      if (!Array.isArray(datos)) throw new Error('Respuesta inválida')
      setProductosPrueba(datos)
    } catch (e) {
      setErrorProductosPrueba(`No se pudo consultar el catálogo de pruebas: ${e.message}`)
    }
  }

  // Cargar información inicial
  useEffect(() => {
    const controlador = new AbortController()

    async function cargarTodo() {
      const signal = controlador.signal

      try {
        const datos = await consultar('/health', signal)
        if (!signal.aborted) {
          setBackend(
            datos.status === 'OK'
              ? 'Backend conectado'
              : 'Backend no disponible'
          )
        }
      } catch (e) {
        if (!signal.aborted) {
          setBackend('Backend desconectado')
        }
      }

      const tareas = [
        {
          ruta: '/productos/',
          guardar: setProductos,
          validar: Array.isArray,
        },
        {
          ruta: '/inventario/alertas',
          guardar: setAlertas,
          validar: (d) =>
            Number.isInteger(d?.total_alertas) &&
            Array.isArray(d?.productos),
        },
        {
          ruta: '/ventas/',
          guardar: setVentas,
          validar: Array.isArray,
        },
        {
          ruta: '/inventario/movimientos',
          guardar: setMovimientos,
          validar: Array.isArray,
        },
      ]

      await Promise.all(
        tareas.map(async (tarea) => {
          try {
            const datos = await consultar(tarea.ruta, signal)
            if (!tarea.validar(datos)) {
              throw new Error('Respuesta no válida')
            }
            if (!signal.aborted) tarea.guardar(datos)
          } catch (e) {
            if (!signal.aborted) {
              console.error(tarea.ruta, e)
              tarea.guardar(null)
            }
          }
        })
      )
    }

    cargarTodo()
    return () => controlador.abort()
  }, [seccion])

  // Actualizar datos de una sección
  async function actualizar(tipo) {
    setActualizando(true)
    setError('')

    const tareas = {
      productos: [
        ['/productos/', setProductos],
        ['/inventario/alertas', setAlertas],
      ],
      inventario: [
        ['/productos/', setProductos],
        ['/inventario/alertas', setAlertas],
        ['/inventario/movimientos', setMovimientos],
      ],
      ventas: [
        ['/ventas/', setVentas],
      ],
      reportes: [
        ['/productos/', setProductos],
        ['/inventario/alertas', setAlertas],
        ['/inventario/movimientos', setMovimientos],
        ['/ventas/', setVentas],
      ],
    }

    try {
      const resultados = await Promise.all(
        tareas[tipo].map(async ([ruta]) => consultar(ruta))
      )

      resultados.forEach((datos, indice) => {
        const [ruta, guardar] = tareas[tipo][indice]

        const valido = ruta === '/inventario/alertas'
          ? Number.isInteger(datos?.total_alertas) &&
            Array.isArray(datos?.productos)
          : Array.isArray(datos)

        if (!valido) {
          throw new Error(`Respuesta no válida: ${ruta}`)
        }

        guardar(datos)
      })
    } catch (e) {
      console.error(e)
      setError('No fue posible actualizar todos los datos.')
    } finally {
      setActualizando(false)
    }
  }

  async function verDetalle(id) {
    setIdDetalle(id)
    setDetalleVenta(null)
    setErrorDetalle('')
    setCargandoDetalle(true)

    try {
      const datos = await consultar(`/ventas/${id}`)

      if (!datos || typeof datos !== 'object') {
        throw new Error('Detalle no válido')
      }

      setDetalleVenta(datos)
    } catch (e) {
      console.error(e)
      setErrorDetalle('No fue posible consultar el detalle.')
    } finally {
      setCargandoDetalle(false)
    }
  }

  const nombreSeccion =
    menu.find((m) => m.id === seccion)?.nombre ?? 'Dashboard'

  const activos = (productos ?? []).filter((p) => p.activo === true)
  const pagadas = (ventas ?? []).filter((v) => v.estado === 'PAGADA')
  const pendientes = (ventas ?? []).filter((v) => v.estado === 'PENDIENTE')

  const hoy = fechaChile(new Date())

  const pagadasHoy = pagadas.filter(
    (v) => fechaChile(v.fecha) === hoy
  )

  const totalHoy = pagadasHoy.reduce(
    (suma, v) => suma + Number(v.total || 0),
    0
  )

  const indicadores = [
    {
      titulo: 'Ventas del día',
      valor: ventas === null ? '—' : pesos(totalHoy),
      icono: '💳',
    },
    {
      titulo: 'Productos activos',
      valor: productos === null ? '—' : activos.length,
      icono: '📦',
    },
    {
      titulo: 'Ventas realizadas',
      valor: ventas === null ? '—' : pagadas.length,
      icono: '🛒',
    },
    {
      titulo: 'Alertas de stock',
      valor: alertas === null ? '—' : alertas.total_alertas,
      icono: '⚠️',
    },
  ]

  const productosFiltrados = (productos ?? []).filter((p) => {
    const q = busquedaProducto.toLowerCase().trim()
    return (
      String(p.nombre).toLowerCase().includes(q) ||
      String(p.sku).toLowerCase().includes(q)
    )
  })

  const inventarioFiltrado = activos.filter((p) => {
    const q = busquedaInventario.toLowerCase().trim()
    return (
      String(p.nombre).toLowerCase().includes(q) ||
      String(p.sku).toLowerCase().includes(q)
    )
  })

  const movimientosFiltrados = (movimientos ?? []).filter(
    (m) =>
      filtroMovimientos === 'TODOS' ||
      m.tipo === filtroMovimientos
  )

  const ventasFiltradas = [...(ventas ?? [])]
    .filter(
      (v) =>
        String(v.id).includes(busquedaVenta.trim()) &&
        (filtroVentas === 'TODAS' || v.estado === filtroVentas)
    )
    .sort((a, b) => b.id - a.id)

  function nombreProducto(id) {
    return (
      (productos ?? []).find((p) => p.id === id)?.nombre ??
      `Producto #${id}`
    )
  }

  function estadoProducto(p) {
    if (!p.activo) return 'Inactivo'
    if (p.stock_actual === 0) return 'Sin stock'
    if (p.stock_actual <= p.stock_minimo) return 'Stock bajo'
    return 'Disponible'
  }

  // Reportes: filtro por fecha de creación de venta
  const fechaInicio = periodoReporte === 'TODO'
    ? null
    : fechaHaceDias(Number(periodoReporte) - 1)

  const ventasPeriodo = (ventas ?? []).filter((v) => {
    const fecha = fechaChile(v.fecha)
    return fecha !== null &&
      (fechaInicio === null || fecha >= fechaInicio) &&
      fecha <= hoy
  })

  const pagadasPeriodo = ventasPeriodo.filter(
    (v) => v.estado === 'PAGADA'
  )

  const pendientesPeriodo = ventasPeriodo.filter(
    (v) => v.estado === 'PENDIENTE'
  )

  const ingresosPeriodo = pagadasPeriodo.reduce(
    (suma, v) => suma + Number(v.total || 0),
    0
  )

  const ticketPromedio = pagadasPeriodo.length > 0
    ? ingresosPeriodo / pagadasPeriodo.length
    : 0

  // Agrupar ventas pagadas por día
  const ventasPorDia = {}

  pagadasPeriodo.forEach((venta) => {
    const dia = fechaChile(venta.fecha)
    if (!dia) return

    if (!ventasPorDia[dia]) {
      ventasPorDia[dia] = {
        fecha: dia,
        total: 0,
        cantidad: 0,
      }
    }

    ventasPorDia[dia].total += Number(venta.total || 0)
    ventasPorDia[dia].cantidad += 1
  })

  const datosGrafico = Object.values(ventasPorDia)
    .sort((a, b) => a.fecha.localeCompare(b.fecha))

  const maximoGrafico = Math.max(
    1,
    ...datosGrafico.map((d) => d.total)
  )

  const totalEstados = ventasPeriodo.length

  const porcentajePagadas = totalEstados > 0
    ? (pagadasPeriodo.length / totalEstados) * 100
    : 0

  const porcentajePendientes = totalEstados > 0
    ? (pendientesPeriodo.length / totalEstados) * 100
    : 0

  const otrosEstados = totalEstados -
    pagadasPeriodo.length -
    pendientesPeriodo.length

  const porcentajeOtros = totalEstados > 0
    ? (otrosEstados / totalEstados) * 100
    : 0

  const unidades = activos.reduce(
    (suma, p) => suma + Number(p.stock_actual || 0),
    0
  )

  const entradas = (movimientos ?? []).filter(
    (m) => m.tipo === 'ENTRADA'
  ).length

  const salidas = (movimientos ?? []).filter(
    (m) => m.tipo === 'SALIDA'
  ).length

  const campo = {
    padding: '12px 14px',
    border: '1px solid #dce4ea',
    borderRadius: '10px',
    fontSize: '14px',
    background: '#fff',
    color: '#1b2936',
  }

  const boton = {
    padding: '12px 18px',
    border: 'none',
    borderRadius: '10px',
    background: '#153c49',
    color: '#fff',
    fontWeight: 600,
    cursor: 'pointer',
  }

  const barra = {
    height: '14px',
    borderRadius: '8px',
    background: '#e8eef0',
    overflow: 'hidden',
  }

  function tarjeta(titulo, valor, icono) {
    return (
      <article className="indicador" key={titulo}>
        <div className="indicador-icono">{icono}</div>
        <p>{titulo}</p>
        <h3>{valor}</h3>
      </article>
    )
  }

  function etiqueta(estado) {
    return (
      <span className={
        estado === 'PAGADA' ||
        estado === 'Disponible' ||
        estado === 'ENTRADA'
          ? 'estado pagada'
          : 'estado pendiente'
      }>
        {estado}
      </span>
    )
  }

  function botonActualizar(tipo, texto) {
    return (
      <button
        type="button"
        style={boton}
        disabled={actualizando}
        onClick={() => actualizar(tipo)}
      >
        {actualizando ? 'Actualizando...' : `↻ ${texto}`}
      </button>
    )
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="marca">
          <span className="marca-icono">▣</span>
          <div>
            <strong>SmartPOS</strong>
            <small>Validación Getnet C2C - UAT</small>
          </div>
        </div>

        <p className="menu-etiqueta">MENÚ PRINCIPAL</p>

        <nav className="menu">
          {menu.map((m) => (
            <button
              key={m.id}
              type="button"
              className={
                seccion === m.id
                  ? 'menu-item activo'
                  : 'menu-item'
              }
              onClick={() => setSeccion(m.id)}
            >
              <span>{m.icono}</span>
              {m.nombre}
            </button>
          ))}
        </nav>

        <div className="sidebar-pie">
          <span className="estado-punto" />
          Entorno de pruebas - Getnet UAT
        </div>
      </aside>

      <main className="contenido">
        <header className="encabezado">
          <div>
            <p className="subtitulo">Panel de validación</p>
            <h1>{nombreSeccion}</h1>
          </div>
          <div className="usuario">{backend}</div>
        </header>

        {seccion === 'integracion' && (
          <IntegracionGetnet />
        )}

        {seccion === 'dashboard' && (
          <>
            <div className="bienvenida">
              <div>
                <h2>Bienvenido a SmartPOS</h2>
                <p>
                  Consulta ventas de prueba y realiza seguimiento de pagos
                  desde un solo lugar.
                </p>
              </div>
              <span className="etiqueta-demo">DATOS DEL PROTOTIPO</span>
            </div>

            <section className="indicadores">
              {indicadores.map((i) =>
                tarjeta(i.titulo, i.valor, i.icono)
              )}
            </section>

            <section className="panel">
              <div className="panel-titulo">
                <h2>Ventas recientes</h2>
                <span>Información del backend</span>
              </div>

              <div className="tabla-contenedor">
                <table>
                  <thead>
                    <tr>
                      <th>Venta</th>
                      <th>Total</th>
                      <th>Estado</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ventas === null ? (
                      <tr>
                        <td colSpan={3}>No se pudieron cargar las ventas.</td>
                      </tr>
                    ) : ventas.length === 0 ? (
                      <tr>
                        <td colSpan={3}>No hay ventas registradas.</td>
                      </tr>
                    ) : (
                      [...ventas]
                        .sort((a, b) => b.id - a.id)
                        .slice(0, 5)
                        .map((v) => (
                          <tr key={v.id}>
                            <td>#{String(v.id).padStart(3, '0')}</td>
                            <td>{pesos(v.total)}</td>
                            <td>{etiqueta(v.estado)}</td>
                          </tr>
                        ))
                    )}
                  </tbody>
                </table>
              </div>
            </section>

            <ResumenPagosDashboard />
            <IndicadoresValidacionDashboard />
          </>
        )}

        {seccion === 'productos' && (
          <>
            <div className="bienvenida">
              <div>
                <h2>Gestión de productos</h2>
                <p>
                  Consulta productos, precios y disponibilidad.
                </p>
              </div>
              <span className="etiqueta-demo">PRINCIPAL: SOLO LECTURA</span>
            </div>

            <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginBottom: 18 }}>
              <button
                type="button"
                style={boton}
                onClick={() => {
                  setMostrarCatalogoPrueba(true)
                  setMostrarNuevoProducto(true)
                  setProductoEditando(null)
                  cargarProductosPrueba()
                }}
              >
                + Nuevo producto (pruebas)
              </button>
              <button
                type="button"
                style={{ ...boton, background: '#286779' }}
                onClick={() => {
                  const siguiente = !mostrarCatalogoPrueba
                  setMostrarCatalogoPrueba(siguiente)
                  setMostrarNuevoProducto(false)
                  setProductoEditando(null)
                  if (siguiente) cargarProductosPrueba()
                }}
              >
                {mostrarCatalogoPrueba ? 'Ocultar catálogo de pruebas' : 'Ver catálogo de pruebas'}
              </button>
            </div>

            {mostrarCatalogoPrueba && (
              <>
                {mostrarNuevoProducto && (
                  <NuevoProducto
                    alGuardar={() => cargarProductosPrueba()}
                    alCancelar={() => setMostrarNuevoProducto(false)}
                  />
                )}

                {productoEditando && (
                  <EditarProducto
                    key={productoEditando.id}
                    producto={productoEditando}
                    alGuardar={async () => {
                      await cargarProductosPrueba()
                      setProductoEditando(null)
                    }}
                    alCancelar={() => setProductoEditando(null)}
                  />
                )}

                <section className="panel">
                  <div className="panel-titulo">
                    <h2>Catálogo de pruebas (edición habilitada)</h2>
                    <span>smartpos_test_db · Puerto 8001</span>
                  </div>
                  <p style={{ marginBottom: 12, color: '#536775' }}>
                    Solo los productos de esta tabla pueden editarse. El catálogo principal sigue siendo de solo lectura.
                  </p>
                  <div style={{ marginBottom: 16 }}>
                    <button type="button" style={boton} onClick={cargarProductosPrueba}>
                      Actualizar pruebas
                    </button>
                  </div>
                  {errorProductosPrueba && <p role="alert" style={{ color: '#b42318' }}>{errorProductosPrueba}</p>}
                  <div className="tabla-contenedor">
                    <table>
                      <thead>
                        <tr>
                          <th>SKU</th><th>Producto</th><th>Precio</th>
                          <th>Stock actual</th><th>Stock mínimo</th><th>Acciones</th>
                        </tr>
                      </thead>
                      <tbody>
                        {productosPrueba === null ? (
                          <tr><td colSpan={6}>Cargando catálogo de pruebas...</td></tr>
                        ) : productosPrueba.length === 0 ? (
                          <tr><td colSpan={6}>No hay productos de prueba.</td></tr>
                        ) : productosPrueba.map((p) => (
                          <tr key={p.id}>
                            <td>{p.sku}</td>
                            <td>{p.nombre}</td>
                            <td>{pesos(p.precio)}</td>
                            <td>{p.stock_actual}</td>
                            <td>{p.stock_minimo}</td>
                            <td>
                              <button
                                type="button"
                                style={{ ...boton, padding: '8px 12px', fontSize: 12 }}
                                onClick={() => {
                                  setMostrarNuevoProducto(false)
                                  setProductoEditando(p)
                                }}
                              >
                                Editar
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              </>
            )}

            <section className="panel">
              <div className="panel-titulo">
                <h2>Listado de productos (principal, solo lectura)</h2>
                <span>
                  {productos === null
                    ? 'Sin datos'
                    : `${productosFiltrados.length} encontrados`}
                </span>
              </div>

              <div style={{
                display: 'flex',
                gap: 12,
                flexWrap: 'wrap',
                marginBottom: 20,
              }}>
                <input
                  style={{ ...campo, flex: '1 1 240px' }}
                  placeholder="Buscar por nombre o SKU..."
                  value={busquedaProducto}
                  onChange={(e) => setBusquedaProducto(e.target.value)}
                />
                {botonActualizar('productos', 'Actualizar')}
              </div>

              {error && <p style={{ color: '#b42318' }}>{error}</p>}

              <div className="tabla-contenedor">
                <table>
                  <thead>
                    <tr>
                      <th>SKU</th>
                      <th>Producto</th>
                      <th>Precio</th>
                      <th>Stock actual</th>
                      <th>Stock mínimo</th>
                      <th>Estado</th>
                    </tr>
                  </thead>
                  <tbody>
                    {productos === null ? (
                      <tr>
                        <td colSpan={6}>No se pudieron cargar los productos.</td>
                      </tr>
                    ) : productosFiltrados.length === 0 ? (
                      <tr>
                        <td colSpan={6}>No se encontraron productos.</td>
                      </tr>
                    ) : (
                      productosFiltrados.map((p) => (
                        <tr key={p.id}>
                          <td>{p.sku}</td>
                          <td><strong>{p.nombre}</strong></td>
                          <td>{pesos(p.precio)}</td>
                          <td>{p.stock_actual}</td>
                          <td>{p.stock_minimo}</td>
                          <td>{etiqueta(estadoProducto(p))}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}

        {seccion === 'inventario' && (
          <>
            <MovimientoInventario />
            <ExistenciasPruebas />
            <HistorialMovimientosPruebas />
            <AlertasInventarioPruebas />

            <div className="bienvenida">
              <div>
                <h2>Control de inventario</h2>
                <p>
                  Consulta existencias, movimientos y alertas.
                </p>
              </div>
              <span className="etiqueta-demo">SOLO LECTURA</span>
            </div>

            <section className="indicadores">
              {tarjeta(
                'Productos activos',
                productos === null ? '—' : activos.length,
                '📦'
              )}
              {tarjeta(
                'Unidades disponibles',
                productos === null ? '—' : unidades,
                '🧮'
              )}
              {tarjeta(
                'Alertas de stock',
                alertas?.total_alertas ?? '—',
                '⚠️'
              )}
              {tarjeta(
                'Movimientos registrados',
                movimientos?.length ?? '—',
                '🔄'
              )}
            </section>

            <section className="panel">
              <div className="panel-titulo">
                <h2>Existencias por producto</h2>
                <span>Stock actual y mínimo</span>
              </div>

              <div style={{
                display: 'flex',
                gap: 12,
                flexWrap: 'wrap',
                marginBottom: 20,
              }}>
                <input
                  style={{ ...campo, flex: '1 1 240px' }}
                  placeholder="Buscar producto o SKU..."
                  value={busquedaInventario}
                  onChange={(e) =>
                    setBusquedaInventario(e.target.value)
                  }
                />
                {botonActualizar('inventario', 'Actualizar inventario')}
              </div>

              {error && <p style={{ color: '#b42318' }}>{error}</p>}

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
                    {productos === null ? (
                      <tr>
                        <td colSpan={5}>No se pudieron cargar los productos.</td>
                      </tr>
                    ) : inventarioFiltrado.length === 0 ? (
                      <tr>
                        <td colSpan={5}>No se encontraron productos activos.</td>
                      </tr>
                    ) : (
                      inventarioFiltrado.map((p) => (
                        <tr key={p.id}>
                          <td>{p.sku}</td>
                          <td><strong>{p.nombre}</strong></td>
                          <td>{p.stock_actual}</td>
                          <td>{p.stock_minimo}</td>
                          <td>{etiqueta(estadoProducto(p))}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="panel">
              <div className="panel-titulo">
                <h2>Historial de movimientos</h2>
                <span>Entradas y salidas registradas</span>
              </div>

              <div style={{ marginBottom: 20 }}>
                <select
                  style={campo}
                  value={filtroMovimientos}
                  onChange={(e) =>
                    setFiltroMovimientos(e.target.value)
                  }
                >
                  <option value="TODOS">Todos los movimientos</option>
                  <option value="ENTRADA">Entradas</option>
                  <option value="SALIDA">Salidas</option>
                </select>
              </div>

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
                    {movimientos === null ? (
                      <tr>
                        <td colSpan={8}>No se pudieron cargar los movimientos.</td>
                      </tr>
                    ) : movimientosFiltrados.length === 0 ? (
                      <tr>
                        <td colSpan={8}>No hay movimientos para mostrar.</td>
                      </tr>
                    ) : (
                      movimientosFiltrados.map((m) => (
                        <tr key={m.id}>
                          <td>#{m.id}</td>
                          <td>{nombreProducto(m.producto_id)}</td>
                          <td>{etiqueta(m.tipo)}</td>
                          <td>{m.cantidad}</td>
                          <td>{m.stock_anterior}</td>
                          <td>{m.stock_nuevo}</td>
                          <td>{m.motivo}</td>
                          <td>{fechaCompleta(m.fecha)}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="panel">
              <div className="panel-titulo">
                <h2>Alertas de inventario</h2>
                <span>Productos bajo el stock mínimo</span>
              </div>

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
                    {alertas === null ? (
                      <tr>
                        <td colSpan={5}>No se pudieron cargar las alertas.</td>
                      </tr>
                    ) : alertas.productos.length === 0 ? (
                      <tr>
                        <td colSpan={5}>No hay alertas de stock.</td>
                      </tr>
                    ) : (
                      alertas.productos.map((a) => (
                        <tr key={a.producto_id}>
                          <td>{a.sku}</td>
                          <td>{a.nombre}</td>
                          <td>{a.stock_actual}</td>
                          <td>{a.stock_minimo}</td>
                          <td>
                            {etiqueta(
                              a.estado === 'SIN_STOCK'
                                ? 'Sin stock'
                                : 'Stock bajo'
                            )}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}

        {seccion === 'ventas' && (
          <>
            <div className="bienvenida">
              <div>
                <h2>Gestión de ventas</h2>
                <p>
                  Consulta ventas registradas y detalles.
                </p>
              </div>
              <span className="etiqueta-demo">SOLO LECTURA</span>
            </div>

            <section className="indicadores">
              {tarjeta(
                'Ventas registradas',
                ventas?.length ?? '—',
                '🛒'
              )}
              {tarjeta(
                'Ventas pagadas',
                ventas === null ? '—' : pagadas.length,
                '✅'
              )}
              {tarjeta(
                'Ventas pendientes',
                ventas === null ? '—' : pendientes.length,
                '⏳'
              )}
              {tarjeta(
                'Total de ventas pagadas',
                ventas === null
                  ? '—'
                  : pesos(pagadas.reduce(
                      (s, v) => s + Number(v.total || 0),
                      0
                    )),
                '💰'
              )}
            </section>

            <section className="panel">
              <div className="panel-titulo">
                <h2>Listado de ventas</h2>
                <span>
                  {ventas === null
                    ? 'Sin datos'
                    : `${ventasFiltradas.length} ventas encontradas`}
                </span>
              </div>

              <div style={{
                display: 'flex',
                gap: 12,
                flexWrap: 'wrap',
                marginBottom: 20,
              }}>
                <input
                  style={{ ...campo, flex: '1 1 200px' }}
                  placeholder="Buscar por ID de venta..."
                  value={busquedaVenta}
                  onChange={(e) => setBusquedaVenta(e.target.value)}
                />

                <select
                  style={campo}
                  value={filtroVentas}
                  onChange={(e) => setFiltroVentas(e.target.value)}
                >
                  <option value="TODAS">Todos los estados</option>
                  <option value="PENDIENTE">Pendiente</option>
                  <option value="PAGADA">Pagada</option>
                </select>

                {botonActualizar('ventas', 'Actualizar ventas')}
              </div>

              {error && <p style={{ color: '#b42318' }}>{error}</p>}

              <div className="tabla-contenedor">
                <table>
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Fecha</th>
                      <th>Total</th>
                      <th>Estado</th>
                      <th>Detalle</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ventas === null ? (
                      <tr>
                        <td colSpan={5}>No se pudieron cargar las ventas.</td>
                      </tr>
                    ) : ventasFiltradas.length === 0 ? (
                      <tr>
                        <td colSpan={5}>No se encontraron ventas.</td>
                      </tr>
                    ) : (
                      ventasFiltradas.map((v) => (
                        <tr key={v.id}>
                          <td>
                            <strong>
                              #{String(v.id).padStart(3, '0')}
                            </strong>
                          </td>
                          <td>{fechaCompleta(v.fecha)}</td>
                          <td>{pesos(v.total)}</td>
                          <td>{etiqueta(v.estado)}</td>
                          <td>
                            <button
                              type="button"
                              style={{
                                ...boton,
                                padding: '8px 12px',
                                fontSize: 12,
                              }}
                              onClick={() => verDetalle(v.id)}
                            >
                              Ver detalle
                            </button>
                            <button
                              type="button"
                              style={{
                                ...boton,
                                padding: '8px 12px',
                                fontSize: 12,
                                marginLeft: 8,
                                backgroundColor: '#167d6a',
                                color: '#ffffff',
                              }}
                              onClick={() => setSeccion('pagos')}
                              title="Abrir consulta manual en el entorno de pruebas"
                            >
                              Ir a pagos de prueba
                            </button>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </section>

            {idDetalle !== null && (
              <section className="panel">
                <div className="panel-titulo">
                  <h2>Detalle de venta #{idDetalle}</h2>
                  <button
                    type="button"
                    style={boton}
                    onClick={() => {
                      setIdDetalle(null)
                      setDetalleVenta(null)
                      setErrorDetalle('')
                    }}
                  >
                    Cerrar
                  </button>
                </div>

                {cargandoDetalle ? (
                  <p>Consultando detalle...</p>
                ) : errorDetalle ? (
                  <p style={{ color: '#b42318' }}>
                    {errorDetalle}
                  </p>
                ) : detalleVenta && (
                  <>
                    <p>
                      <strong>ID:</strong> #{detalleVenta.id}
                    </p>
                    <p>
                      <strong>Estado:</strong>{' '}
                      {detalleVenta.estado}
                    </p>
                    <p>
                      <strong>Total:</strong>{' '}
                      {pesos(detalleVenta.total)}
                    </p>

                    {Array.isArray(detalleVenta.detalles) && (
                      <div className="tabla-contenedor">
                        <table>
                          <thead>
                            <tr>
                              <th>Producto</th>
                              <th>Cantidad</th>
                              <th>Precio unitario</th>
                              <th>Subtotal</th>
                            </tr>
                          </thead>
                          <tbody>
                            {detalleVenta.detalles.map((d, i) => (
                              <tr key={d.id ?? i}>
                                <td>
                                  {d.nombre ??
                                    nombreProducto(d.producto_id)}
                                </td>
                                <td>{d.cantidad}</td>
                                <td>
                                  {pesos(d.precio_unitario ?? 0)}
                                </td>
                                <td>
                                  {pesos(
                                    d.subtotal ??
                                    d.cantidad *
                                      (d.precio_unitario ?? 0)
                                  )}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </>
                )}
              </section>
            )}
          </>
        )}

        {seccion === 'pagos' && <SeguimientoPagos />}

        {seccion === 'reportes' && (
          <>
            <div className="bienvenida">
              <div>
                <h2>Reportes comerciales</h2>
                <p>
                  Analiza ventas, ingresos e inventario
                  con información de PostgreSQL.
                </p>
              </div>
              <span className="etiqueta-demo">DATOS DEL PROTOTIPO</span>
            </div>

            <section className="panel">
              <div className="panel-titulo">
                <div>
                  <h2>Período del reporte</h2>
                  <span>
                    Filtrado por fecha de creación de la venta
                  </span>
                </div>
              </div>

                            <div style={{
                display: 'flex',
                gap: 12,
                flexWrap: 'wrap',
                alignItems: 'center',
              }}>
                <select
                  style={campo}
                  value={periodoReporte}
                  onChange={(e) => setPeriodoReporte(e.target.value)}
                >
                  <option value="7">Últimos 7 días</option>
                  <option value="30">Últimos 30 días</option>
                  <option value="TODO">Todo el historial</option>
                </select>

                {botonActualizar('reportes', 'Actualizar reportes')}
              </div>

              {error && (
                <p style={{ color: '#b42318' }}>{error}</p>
              )}
            </section>

            <section className="indicadores">
              {tarjeta(
                'Ingresos de ventas pagadas',
                ventas === null ? '—' : pesos(ingresosPeriodo),
                '💰'
              )}
              {tarjeta(
                'Ventas pagadas',
                ventas === null ? '—' : pagadasPeriodo.length,
                '✅'
              )}
              {tarjeta(
                'Ventas pendientes',
                ventas === null ? '—' : pendientesPeriodo.length,
                '⏳'
              )}
              {tarjeta(
                'Ticket promedio pagado',
                ventas === null ? '—' : pesos(ticketPromedio),
                '🧾'
              )}
            </section>

            <section className="panel">
              <div className="panel-titulo">
                <div>
                  <h2>Ingresos por día</h2>
                  <span>
                    Total de ventas con estado PAGADA,
                    agrupadas por fecha de creación
                  </span>
                </div>
              </div>

              {ventas === null ? (
                <p>No fue posible cargar los datos del gráfico.</p>
              ) : datosGrafico.length === 0 ? (
                <p>
                  No hay ventas pagadas en el período seleccionado.
                </p>
              ) : (
                <div style={{
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 18,
                  padding: '12px 0',
                }}>
                  {datosGrafico.map((dato) => (
                    <div key={dato.fecha}>
                      <div style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        gap: 12,
                        marginBottom: 8,
                        fontSize: 13,
                      }}>
                        <strong>{fechaCorta(dato.fecha)}</strong>
                        <span>
                          {pesos(dato.total)}
                          {' · '}
                          {dato.cantidad} venta(s)
                        </span>
                      </div>

                      <div style={barra}>
                        <div style={{
                          height: '100%',
                          width: `${dato.total / maximoGrafico * 100}%`,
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
                  <h2>Distribución de ventas por estado</h2>
                  <span>
                    {ventas === null
                      ? 'Sin datos'
                      : `${totalEstados} ventas en el período`}
                  </span>
                </div>
              </div>

              {ventas === null ? (
                <p>No fue posible cargar las ventas.</p>
              ) : totalEstados === 0 ? (
                <p>No hay ventas en el período seleccionado.</p>
              ) : (
                <div style={{
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 22,
                  padding: '12px 0',
                }}>
                  {[
                    {
                      nombre: 'Pagadas',
                      cantidad: pagadasPeriodo.length,
                      porcentaje: porcentajePagadas,
                      color: '#2b9c91',
                    },
                    {
                      nombre: 'Pendientes',
                      cantidad: pendientesPeriodo.length,
                      porcentaje: porcentajePendientes,
                      color: '#e9a23b',
                    },
                    {
                      nombre: 'Otros estados',
                      cantidad: otrosEstados,
                      porcentaje: porcentajeOtros,
                      color: '#8393a5',
                    },
                  ].map((dato) => (
                    <div key={dato.nombre}>
                      <div style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        marginBottom: 8,
                        fontSize: 14,
                      }}>
                        <strong>{dato.nombre}</strong>
                        <span>
                          {dato.cantidad}
                          {' · '}
                          {dato.porcentaje.toFixed(1)}%
                        </span>
                      </div>

                      <div style={barra}>
                        <div style={{
                          height: '100%',
                          width: `${dato.porcentaje}%`,
                          background: dato.color,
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
                  <h2>Resumen de inventario</h2>
                  <span>
                    Existencias y movimientos acumulados
                    de todo el historial
                  </span>
                </div>
              </div>

              <section className="indicadores">
                {tarjeta(
                  'Productos activos',
                  productos === null ? '—' : activos.length,
                  '📦'
                )}
                {tarjeta(
                  'Unidades disponibles',
                  productos === null ? '—' : unidades,
                  '🧮'
                )}
                {tarjeta(
                  'Entradas registradas',
                  movimientos === null ? '—' : entradas,
                  '📥'
                )}
                {tarjeta(
                  'Salidas registradas',
                  movimientos === null ? '—' : salidas,
                  '📤'
                )}
              </section>

              <p style={{ marginTop: 18 }}>
                <strong>Alertas de stock:</strong>{' '}
                {alertas === null
                  ? 'No disponibles'
                  : alertas.total_alertas}
              </p>

              <p style={{
                fontSize: 13,
                color: '#667785',
                marginTop: 12,
              }}>
                Las entradas y salidas representan cantidad
                de movimientos registrados, no unidades.
                Este resumen de inventario no utiliza
                el filtro de fechas de ventas.
              </p>
            </section>

            <section className="panel">
              <div className="panel-titulo">
                <div>
                  <h2>Detalle de ventas del período</h2>
                  <span>Información utilizada en el reporte</span>
                </div>
              </div>

              <div className="tabla-contenedor">
                <table>
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Fecha de creación</th>
                      <th>Total</th>
                      <th>Estado</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ventas === null ? (
                      <tr>
                        <td colSpan={4}>
                          No se pudieron cargar las ventas.
                        </td>
                      </tr>
                    ) : ventasPeriodo.length === 0 ? (
                      <tr>
                        <td colSpan={4}>
                          No hay ventas en este período.
                        </td>
                      </tr>
                    ) : (
                      [...ventasPeriodo]
                        .sort((a, b) => b.id - a.id)
                        .map((v) => (
                          <tr key={v.id}>
                            <td>#{v.id}</td>
                            <td>{fechaCompleta(v.fecha)}</td>
                            <td>{pesos(v.total)}</td>
                            <td>{etiqueta(v.estado)}</td>
                          </tr>
                        ))
                    )}
                  </tbody>
                </table>
              </div>
            </section>
            <ReportesPruebas />
          </>
        )}
      </main>
    </div>
  )
}

export default App
