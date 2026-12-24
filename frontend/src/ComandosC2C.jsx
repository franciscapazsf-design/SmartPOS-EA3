import { useEffect, useRef, useState } from 'react'
import './ComandosC2C.css'

const base = '/api-pruebas/integracion-getnet/comandos'
const grupos = [
  ['Preparación', ['version', 'auth', 'todos', 'sucursal', 'poll']],
  ['Operaciones', ['sale', 'refund', 'return', 'details', 'duplicate', 'close']],
  ['Consultas', ['cloud', 'get_transaction']],
  ['Terminal', ['bioauth', 'c2cmode', 'printservice']],
]
const notas = {
  version: 'Consulta la versión anunciada por el servidor.',
  auth: 'Comprueba las credenciales del perfil. El token permanece en el servidor.',
  todos: 'Busca los terminales del comercio. Puedes seleccionar uno para este panel.',
  sucursal: 'Una lista vacía indica que no se encontraron terminales para la sucursal.',
  poll: 'Comprueba la conexión del terminal. Esta prueba no genera un pago.',
  sale: 'Envía una sola venta de prueba. Si queda pendiente, consulta su ID antes de continuar.',
  refund: 'Usa el número de operación del comprobante original que quieres anular.',
  return: 'Usa el código de autorización original y verifica el monto que quieres devolver.',
  details:
    'Obtén el detalle del lote antes del cierre. Desmarca impresión para ver los datos en pantalla.',
  duplicate: 'Ingresa 0 para el último comprobante o el número de una operación específica.',
  close:
    'El cierre elimina las operaciones almacenadas en el POS. Verifica los pendientes y guarda el detalle antes de cerrar.',
  cloud:
    'Consulta la referencia en Getnet Cloud. Si la operación sigue en proceso, evita reenviarla.',
  get_transaction: 'Consulta el ID almacenado en el terminal antes del cierre del lote.',
  bioauth: 'Usa solo una identidad de prueba habilitada. La bitácora omite el RUT.',
  c2cmode: 'Selecciona el modo que debe quedar en el terminal y comprueba el valor devuelto.',
  printservice: 'Usa datos de prueba. Puedes editar las líneas de impresión antes de enviarlas.',
}
const textos = {
  RESERVADA: 'Envío reservado',
  AUTENTICADO: 'Autenticación correcta',
  DISPONIBLE: 'API disponible',
  LISTADO: 'Listado recibido',
  CONECTADO: 'POS conectado',
  NO_CONECTADO: 'POS sin conexión',
  APROBADA_POS: 'Venta aprobada por el POS',
  RECHAZADA_POS: 'Rechazo del POS',
  CANCELADA_POS: 'Operación cancelada',
  EN_PROCESO: 'En proceso',
  ENVIADA: 'Enviada · espera el resultado',
  CONSULTADA: 'Consulta recibida',
  CONSULTA_VERIFICADA: 'Consulta verificada · solo lectura',
  RECUPERADA_POS: 'Resultado recuperado',
  NO_ENCONTRADA: 'Transacción no encontrada',
  INCIERTO: 'Resultado incierto',
  INCONSISTENTE: 'Los datos no coinciden',
  ERROR_API: 'Error del servidor',
  ERROR_CONSULTA: 'Consulta sin confirmar',
  ANULADA: 'Anulación confirmada',
  DEVUELTA: 'Devolución confirmada',
  CERRADO: 'Cierre confirmado',
  DETALLE: 'Detalle recibido',
  DUPLICADO: 'Duplicado obtenido',
  IMPRESA: 'Impresión confirmada',
  MODO_CONFIRMADO: 'Modo confirmado',
  VALIDADA: 'Validación correcta',
  SIN_VALIDAR: 'Identidad sin validar',
  SIN_DETALLE: 'Falta el detalle del lote',
}
const nombres = {
  codigoAPI: 'Código API',
  codigoPOS: 'Código POS',
  funcion: 'Función',
  idPosTxs: 'ID Getnet',
  idConsultado: 'ID consultado',
  idSolicitudConsulta: 'ID solicitud 99',
  monto: 'Monto',
  operationId: 'N.º de operación',
  total: 'Registros',
  medio: 'Medio de pago',
  desatendido: 'Modo desatendido',
  control: 'Control de identidad',
  coincide: 'Coincidencia',
  referenciaValidada: 'Referencia validada',
  version: 'Versión de API',
  verificacion: 'Folio de consulta',
}
const camposTecnicos = {
  ResponseMessage: 'Mensaje del POS',
  Ticket: 'Ticket devuelto',
  AuthorizationCode: 'Código de autorización',
  SharesNumber: 'Número de cuotas',
  SharesAmount: 'Monto de cuota',
  CardType: 'Tipo de tarjeta',
  CardBrand: 'Marca de tarjeta',
  PaymentMethod: 'Código de medio de pago',
  SaleType: 'Tipo de venta (código)',
  Tip: 'Propina',
  Cashback: 'Vuelto',
  AccountingDate: 'Fecha contable',
  RealDate: 'Fecha de operación',
  EntryMode: 'Modo de entrada',
  PosMode: 'Modo POS',
  EmployeeId: 'Vendedor',
  IntegrationType: 'Tipo de integración',
  RutMatch: 'Identidad coincidente',
  RutCheckResult: 'Control de identidad',
}
const impresora = [
  { printSeq: 1, type: 'text', encode: '', data: 'SMARTPOS • PRUEBA', align: 'center' },
  { printSeq: 2, type: 'text', encode: '', data: 'Sin valor comercial', align: 'center' },
]
const pesos = (x) => '$' + Number(x).toLocaleString('es-CL')
const fecha = (x) => new Date(x).toLocaleString('es-CL', { timeZone: 'America/Santiago' })
function semilla() {
  return {
    idsucursal: 1,
    amount: 1000,
    intento: 1,
    printOnPos: false,
    employeeId: 1,
    saleType: 0,
    authBio: false,
    authType: 0,
    operationId: 1,
    c2cMode: false,
    idPosTxs: '1',
    details: JSON.stringify(impresora, null, 2),
  }
}
async function api(ruta, cuerpo, signal) {
  const resp = await fetch(base + ruta, {
    method: cuerpo ? 'POST' : 'GET',
    cache: 'no-store',
    credentials: 'same-origin',
    signal,
    ...(cuerpo
      ? { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) }
      : {}),
  })
  const datos = await resp.json().catch(() => null)
  if (!resp.ok || !datos)
    throw new Error(
      typeof datos?.detail === 'string'
        ? datos.detail
        : 'No se pudo leer el resultado. Revisa el historial antes de continuar.',
    )
  return datos
}
function salida(valor) {
  return typeof valor === 'boolean' ? (valor ? 'Sí' : 'No') : String(valor)
}
function Lectura({ resultado: r }) {
  return (
    <>
      <strong className="cc-estado">{textos[r.estado] || r.estado}</strong>
      <dl>
        {Object.entries(r)
          .filter(([k]) => nombres[k] && !(k === 'idPosTxs' && r.idSolicitudConsulta))
          .map(([k, v]) => (
            <div key={k}>
              <dt>{nombres[k]}</dt>
              <dd>{k === 'monto' ? pesos(v) : salida(v)}</dd>
            </div>
          ))}
      </dl>
      {r.respuestaTecnica && Object.keys(r.respuestaTecnica).length > 0 && (
        <div className="cc-tecnica">
          {Object.keys(camposTecnicos).some(k => k in r.respuestaTecnica) && (
            <details>
              <summary>Detalle de la transacción</summary>
              <dl>
                {Object.entries(camposTecnicos).filter(([k]) => k in r.respuestaTecnica).map(([k, label]) => (
                  <div key={k}>
                    <dt>{label}</dt>
                    <dd>{['SharesAmount', 'Tip', 'Cashback'].includes(k) ? pesos(r.respuestaTecnica[k]) : salida(r.respuestaTecnica[k])}</dd>
                  </div>
                ))}
              </dl>
            </details>
          )}
          <details>
            <summary>Respuesta técnica JSON</summary>
            <p>Campos recibidos y permitidos del Response Object. Se omiten datos sensibles y campos no disponibles.</p>
            <pre tabIndex={0}>{JSON.stringify(r.respuestaTecnica, null, 2)}</pre>
          </details>
        </div>
      )}
      {r.ventas?.length > 0 && (
        <div className="cc-scroll">
          <table>
            <thead>
              <tr>
                <th>Operación</th>
                <th>Monto</th>
                <th>Código POS</th>
              </tr>
            </thead>
            <tbody>
              {r.ventas.map((v, i) => (
                <tr key={i}>
                  <td>{v.operationId ?? '—'}</td>
                  <td>{v.monto != null ? pesos(v.monto) : '—'}</td>
                  <td>{v.codigoPOS ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

function Ficha({ registro: r, operacion }) {
  // Selección explícita para excluir las opciones de sesión y los datos del formulario.
  const ficha = {
    sistema: 'SmartPOS',
    manual: 'C2C 1.16',
    origen: r.origen,
    folio: r.folio,
    fecha: r.fecha,
    operacion: operacion.nombre,
    comando: operacion.numero,
    intento: r.intento,
    ticket: r.ticket,
    montoSolicitado: r.monto_solicitado,
    operacionSolicitada: r.operacion_solicitada,
    idConsultado: r.consulta_solicitada,
    motivo: r.motivo,
    asincrono: r.asincrono,
    resultado: r.resultado,
    aviso: r.aviso,
  }
  return (
    <a
      className="cc-ficha"
      href={'data:application/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(ficha, null, 2))}
      download={['SmartPOS', r.origen, r.clave, r.folio.slice(0, 8)].join('_') + '.json'}
    >
      Descargar ficha de prueba
    </a>
  )
}

export default function ComandosC2C({ onBloqueo }) {
  const [panel, setPanel] = useState(null)
  const [clave, elegir] = useState('poll')
  const [selector, setSelector] = useState('')
  const [lista, setLista] = useState([])
  const [v, setV] = useState(semilla)
  const [espera, setEspera] = useState(false)
  const [error, setError] = useState('')
  const [respuesta, mostrar] = useState(null)
  const [revision, revisar] = useState(null)
  const [asyncMode, cambiarModo] = useState(false)
  const [escenario, setEscenario] = useState('normal')
  const [motivo, setMotivo] = useState('')
  const [producto, setProducto] = useState('')
  const [cantidad, setCantidad] = useState(1)
  const [venta, setVenta] = useState('')
  const [filtro, setFiltro] = useState('')
  const candado = useRef(false)
  const foco = useRef(null)

  useEffect(() => {
    onBloqueo?.(espera || !!revision)
    return () => onBloqueo?.(false)
  }, [espera, revision, onBloqueo])

  useEffect(() => {
    const abortar = new AbortController()
    api('/panel', null, abortar.signal)
      .then(setPanel)
      .catch((e) => {
        if (!abortar.signal.aborted) setError(e.message)
      })
    return () => abortar.abort()
  }, [])
  const catalogo = Object.fromEntries((panel?.catalogo ?? []).map((o) => [o.clave, o]))
  const op = catalogo[clave]
  const sim = panel?.origen === 'SIMULADO'
  const consulta = ['cloud', 'get_transaction'].includes(clave)
  const cambiar = (k, x) => setV((prev) => ({ ...prev, [k]: x }))

  function limpiar(nueva, inicial = {}) {
    elegir(nueva)
    mostrar(null)
    revisar(null)
    setError('')
    setEscenario('normal')
    setMotivo('')
    cambiarModo(false)
    const iniciales = semilla()
    if (!sim)
      Object.assign(iniciales, {
        amount: '',
        intento: '',
        idsucursal: '',
        idPosTxs: '',
        operationId: '',
      })
    if (nueva === 'duplicate') iniciales.operationId = 0
    setV({ ...iniciales, ...inicial })
  }
  async function actualizar(opcion, mantener = false) {
    if (candado.current) return
    setEspera(true)
    setError('')
    try {
      const p = await api('/panel?selector=' + encodeURIComponent(opcion))
      if (panel?.sesion !== p.sesion) setLista([])
      setPanel(p)
      setSelector(opcion)
      if (!mantener) setVenta('')
      if (!mantener || p.sesion !== panel?.sesion) limpiar(clave)
      else if (respuesta) mostrar(p.historial.find((i) => i.folio === respuesta.folio) || respuesta)
    } catch (e) {
      setError(e.message)
      setPanel(null)
      revisar(null)
      setSelector('')
      setLista([])
    } finally {
      setEspera(false)
    }
  }
  async function intentar(nueva = false) {
    if (candado.current || (nueva ? !producto || !cantidad : !venta)) return
    candado.current = true
    setEspera(true)
    setError('')
    try {
      const origen = nueva
        ? { producto: Number(producto), cantidad: Number(cantidad) }
        : { venta: Number(venta) }
      const item = await api('/intentos', { sesion: panel.sesion, ...origen })
      const p = await api('/panel?selector=' + selector)
      setPanel(p)
      setVenta('')
      setProducto('')
      setCantidad(1)
      setV((prev) => ({ ...prev, intento: item.intento, amount: item.monto }))
    } catch (e) {
      setError(e.message)
    } finally {
      setEspera(false)
      candado.current = false
    }
  }
  function preparar(evento) {
    evento.preventDefault()
    if (revision || espera || candado.current) return
    try {
      const valores = {}
      for (const k of op.campos) {
        if (
          clave === 'sale' &&
          !v.authBio &&
          ['authType', 'rutToValidate', 'amountWithValidation'].includes(k)
        )
          continue
        if (v[k] === '' || v[k] == null) continue
        valores[k] = k === 'details' ? JSON.parse(v[k]) : v[k]
      }
      if (
        clave === 'sale' &&
        !sim &&
        !panel.intentos.some((i) => i.intento === valores.intento && i.monto === valores.amount)
      ) {
        throw new Error('Selecciona un intento registrado.')
      }
      mostrar(null)
      setError('')
      revisar({
        folio: crypto.randomUUID(),
        sesion: panel.sesion,
        selector,
        valores,
        escenario,
        asincrono: asyncMode,
        motivo: consulta ? motivo : null,
        confirmacion: panel.origen + ' ' + (op.numero || clave),
      })
    } catch (e) {
      setError(e instanceof SyntaxError ? 'Corrige el JSON de impresión.' : e.message)
    }
  }
  async function ejecutar() {
    if (candado.current || !revision) return
    candado.current = true
    setEspera(true)
    setError('')
    try {
      const resultado = await api('/ejecutar/' + clave, revision)
      mostrar(resultado)
      if (resultado.terminales) {
        setLista((prev) =>
          resultado.terminales.some((x) => x.selector === selector)
            ? resultado.terminales
            : [...prev.filter((x) => x.selector === selector), ...resultado.terminales],
        )
      }
      if (clave === 'sale')
        setV((prev) => ({
          ...prev,
          intento: sim ? 1 : '',
          amount: sim ? prev.amount : '',
          rutToValidate: '',
        }))
      if (['bioauth', 'return'].includes(clave))
        setV((prev) => ({ ...prev, rutToValidate: '', authorizationCode: '' }))
      const nuevo = await api('/panel?selector=' + selector)
      if (nuevo.sesion !== panel.sesion) throw new Error('Cambió la sesión. Actualiza el panel.')
      setPanel(nuevo)
    } catch (e) {
      setError(e.message + ' Folio ' + revision.folio + '. Revisa el historial antes de repetir.')
    } finally {
      revisar(null)
      setEspera(false)
      candado.current = false
      requestAnimationFrame(() => {
        if (document.activeElement === document.body) foco.current?.focus()
      })
    }
  }
  async function confirmarComercial() {
    if (candado.current || espera || !respuesta || !panel || respuesta.origen !== 'UAT') return
    if (!window.confirm('Confirmar la venta ya aprobada en SmartPOS. Solo se consulta Cloud y, si coincide, se registra el pago y el inventario. No se envía otra venta.')) return
    candado.current = true
    setEspera(true)
    setError('')
    try {
      const actualizado = await api('/confirmar-venta', {
        folio: respuesta.folio, sesion: panel.sesion, selector,
        confirmacion: 'CONFIRMAR CIERRE UAT',
      })
      mostrar(actualizado)
      setPanel(await api('/panel?selector=' + encodeURIComponent(selector)))
    } catch (e) {
      setError(e.message + ' Conserva la ficha. No reenvíes la venta.')
    } finally {
      setEspera(false)
      candado.current = false
    }
  }
  const numero = (k, titulo, min = 1, max = Number.MAX_SAFE_INTEGER, opcional = false) => (
    <label>
      {titulo}
      <input
        type="number"
        min={min}
        max={max}
        step="1"
        required={!opcional}
        value={v[k] ?? ''}
        onChange={(e) => cambiar(k, e.target.value === '' ? '' : Number(e.target.value))}
      />
    </label>
  )
  const check = (k, titulo) => (
    <label className="cc-check">
      <input type="checkbox" checked={!!v[k]} onChange={(e) => cambiar(k, e.target.checked)} />
      {titulo}
    </label>
  )
  const navegacion = (
    <div className="cc-top">
      <div>
        <b>
          {panel?.origen === 'UAT'
            ? 'Getnet UAT'
            : panel
              ? 'Simulación local'
              : 'Panel de comandos'}
        </b>
        <span>{panel?.terminal ?? 'Configura el perfil de pruebas'}</span>
      </div>
      <button
        type="button"
        className="cc-ghost"
        disabled={espera || !!revision}
        onClick={() => actualizar(selector, true)}
      >
        Actualizar panel
      </button>
    </div>
  )
  if (!panel)
    return (
      <section className="cc">
        {navegacion}
        <p role="alert">{error || 'Cargando…'}</p>
      </section>
    )
  const total = Object.values(panel.conteo).reduce((a, b) => a + b, 0)
  return (
    <section className="cc">
      {navegacion}
      <div className="cc-aviso">
        {sim
          ? 'Las respuestas son ficticias. Este panel no envía solicitudes a Getnet.'
          : 'Operaciones sobre el POS de pruebas. Verifica el terminal y la referencia antes de confirmar.'}
      </div>
      {lista.length > 0 && (
        <label className="cc-pos">
          Terminal del panel
          <select
            value={selector}
            disabled={espera || !!revision}
            onChange={(e) => actualizar(e.target.value)}
          >
            <option value="">Usar terminal del perfil</option>
            {lista.map((x) => (
              <option value={x.selector} key={x.selector}>
                {x.nombre}
              </option>
            ))}
          </select>
        </label>
      )}
      <div className="cc-grid">
        <nav aria-label="Acciones C2C">
          {grupos.map(([g, keys]) => (
            <div className="cc-group" key={g}>
              <h3>{g}</h3>
              {keys.map((k) => (
                <button
                  type="button"
                  key={k}
                  aria-pressed={k === clave}
                  disabled={espera || !!revision}
                  onClick={() => limpiar(k)}
                >
                  <em>{catalogo[k].numero ?? catalogo[k].metodo}</em>
                  {catalogo[k].nombre}
                </button>
              ))}
            </div>
          ))}
        </nav>
        <div className="cc-main">
          <article className="cc-card">
            <div className="cc-kicker">
              C2C 1.16 · PÁG. {op.pagina} {op.numero ? ' · COMANDO ' + op.numero : ''}
            </div>
            <h2>{op.nombre}</h2>
            <p className={clave === 'close' ? 'cc-danger' : ''}>{notas[clave]}</p>
            {!revision && (
              <form onSubmit={preparar} autoComplete="off">
                <fieldset disabled={espera}>
                  {clave === 'sucursal' && numero('idsucursal', 'Sucursal', 1, 999999)}
                  {clave === 'sale' && (
                    <>
                      {!sim && (
                        <>
                          <div className="cc-flex">
                            <label>
                              Venta pendiente
                              <input
                                type="number"
                                min="1"
                                value={venta}
                                placeholder="ID de venta"
                                onChange={(e) => setVenta(e.target.value)}
                              />
                            </label>
                            <button
                              type="button"
                              className="cc-ghost"
                              disabled={!venta}
                              onClick={() => intentar()}
                            >
                              Crear intento sin enviar
                            </button>
                          </div>
                          <details>
                            <summary>Preparar una nueva venta de prueba</summary>
                            <p>
                              Se creará una venta pendiente y su intento en SmartPOS. El envío al
                              POS se confirma en otro paso.
                            </p>
                            <label>
                              Producto disponible
                              <select
                                value={producto}
                                onChange={(e) => setProducto(e.target.value)}
                              >
                                <option value="">Selecciona un producto</option>
                                {panel.productos.map((p) => (
                                  <option key={p.id} value={p.id}>
                                    {p.nombre} · {pesos(p.precio)}
                                  </option>
                                ))}
                              </select>
                            </label>
                            <div className="cc-flex">
                              <label>
                                Cantidad
                                <input
                                  type="number"
                                  min="1"
                                  value={cantidad}
                                  onChange={(e) => setCantidad(e.target.value)}
                                />
                              </label>
                              <button
                                type="button"
                                className="cc-ghost"
                                disabled={!producto || !cantidad}
                                onClick={() => intentar(true)}
                              >
                                Crear venta e intento
                              </button>
                            </div>
                          </details>
                          <label>
                            Intento registrado
                            <select
                              required
                              value={v.intento || ''}
                              onChange={(e) => {
                                const i = panel.intentos.find(
                                  (x) => x.intento === Number(e.target.value),
                                )
                                setV((prev) => ({
                                  ...prev,
                                  intento: i?.intento ?? '',
                                  amount: i?.monto ?? '',
                                }))
                              }}
                            >
                              <option value="">Selecciona un intento creado</option>
                              {panel.intentos.map((i) => (
                                <option key={i.intento} value={i.intento}>
                                  Venta {i.venta} · Intento {i.intento} · {pesos(i.monto)}
                                </option>
                              ))}
                            </select>
                          </label>
                        </>
                      )}
                      {sim && (
                        <label>
                          Resultado del ensayo
                          <select value={escenario} onChange={(e) => setEscenario(e.target.value)}>
                            <option value="normal">Aprobación simulada</option>
                            <option value="rechazo">Rechazo simulado</option>
                            <option value="incierto">Incierto para recuperar por ID</option>
                          </select>
                        </label>
                      )}
                      <div className="cc-pair">
                        {sim ? (
                          numero('amount', 'Monto en CLP')
                        ) : (
                          <label>
                            Monto registrado
                            <input readOnly value={v.amount ? pesos(v.amount) : '—'} />
                          </label>
                        )}
                        {numero('employeeId', 'Vendedor', 0, 9999)}
                      </div>
                      <label>
                        Tipo de venta
                        <select
                          value={v.saleType}
                          onChange={(e) => cambiar('saleType', Number(e.target.value))}
                        >
                          {[
                            'Predeterminado',
                            'Compra afecta',
                            'Factura afecta',
                            'Compra exenta',
                            'Factura exenta',
                            'Recaudación afecta',
                            'Recaudación exenta',
                          ].map((t, i) => (
                            <option value={i} key={t}>
                              {t}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        Categoría de pago
                        <select
                          value={v.paymentCategory ?? ''}
                          onChange={(e) => cambiar('paymentCategory', e.target.value)}
                        >
                          <option value="">Predeterminada</option>
                          <option value="FOOD_BENEFIT">Beneficio de alimentación</option>
                        </select>
                      </label>
                      {check('authBio', 'Validar identidad antes del pago')}
                      {v.authBio &&
                        numero(
                          'amountWithValidation',
                          'Monto con validación (opcional)',
                          1,
                          v.amount || Number.MAX_SAFE_INTEGER,
                          true,
                        )}
                    </>
                  )}
                  {(clave === 'bioauth' || (clave === 'sale' && v.authBio)) && (
                    <>
                      <label>
                        Validación
                        <select
                          value={v.authType}
                          onChange={(e) => cambiar('authType', Number(e.target.value))}
                        >
                          <option value="0">QR y chip</option>
                          <option value="1">QR, chip y vigencia</option>
                        </select>
                      </label>
                      <label>
                        RUT de prueba (opcional)
                        <input
                          type="password"
                          maxLength={10}
                          autoComplete="new-password"
                          placeholder="Sin puntos, con guion"
                          value={v.rutToValidate ?? ''}
                          onChange={(e) => cambiar('rutToValidate', e.target.value)}
                        />
                      </label>
                    </>
                  )}
                  {clave === 'return' && (
                    <>
                      <label>
                        Código de autorización
                        <input
                          type="password"
                          required
                          maxLength={20}
                          autoComplete="new-password"
                          value={v.authorizationCode ?? ''}
                          onChange={(e) => cambiar('authorizationCode', e.target.value)}
                        />
                      </label>
                      {numero('amount', 'Monto de devolución en CLP')}
                    </>
                  )}
                  {op.campos.includes('operationId') &&
                    numero('operationId', 'Número de operación', clave === 'duplicate' ? 0 : 1)}
                  {op.campos.includes('printOnPos') && check('printOnPos', 'Imprimir en el POS')}
                  {clave === 'c2cmode' && (
                    <label>
                      Modo del terminal
                      <select
                        value={String(v.c2cMode)}
                        onChange={(e) => cambiar('c2cMode', e.target.value === 'true')}
                      >
                        <option value="false">Atendido</option>
                        <option value="true">Desatendido</option>
                      </select>
                    </label>
                  )}
                  {clave === 'printservice' && (
                    <label>
                      Líneas de impresión (JSON)
                      <textarea
                        rows="10"
                        required
                        spellCheck={false}
                        value={v.details}
                        onChange={(e) => cambiar('details', e.target.value)}
                      />
                    </label>
                  )}
                  {consulta && (
                    <>
                      <label>
                        ID Getnet (idPosTxs)
                        <input
                          inputMode="numeric"
                          required
                          pattern="[1-9][0-9]{0,18}"
                          value={v.idPosTxs}
                          onChange={(e) => cambiar('idPosTxs', e.target.value)}
                        />
                      </label>
                      <label>
                        Motivo
                        <select required value={motivo} onChange={(e) => setMotivo(e.target.value)}>
                          <option value="">Selecciona el motivo</option>
                          {panel.motivos.map((t) => (
                            <option key={t}>{t}</option>
                          ))}
                        </select>
                      </label>
                    </>
                  )}
                  {op.numero && (
                    <label className="cc-check">
                      <input
                        type="checkbox"
                        disabled={!panel.webhook}
                        checked={asyncMode}
                        onChange={(e) => cambiarModo(e.target.checked)}
                      />
                      Respuesta por webhook{!panel.webhook && ' · pendiente de configurar'}
                    </label>
                  )}
                  <button className="cc-primary" type="submit">
                    Revisar solicitud
                  </button>
                </fieldset>
              </form>
            )}
            {revision && (
              <div className="cc-review">
                <b>
                  {sim ? 'Simulación local' : 'Solicitud a Getnet UAT'} · {op.nombre}
                </b>
                <p>{panel.terminal}</p>
                {Object.entries(revision.valores).map(([k, x]) => (
                  <div key={k}>
                    {
                      {
                        amount: 'Monto',
                        intento: 'Intento',
                        printOnPos: 'Impresión',
                        saleType: 'Tipo de venta',
                        operationId: 'N.º de operación',
                        c2cMode: 'Desatendido',
                        idsucursal: 'Sucursal',
                        idPosTxs: 'ID Getnet',
                        employeeId: 'Vendedor',
                        authType: 'Tipo de validación',
                        authBio: 'Validar identidad',
                        rutToValidate: 'RUT',
                        authorizationCode: 'Autorización',
                        paymentCategory: 'Categoría',
                        details: 'Líneas',
                        amountWithValidation: 'Monto con validación',
                      }[k]
                    }
                    {' · '}
                    <b>
                      {['rutToValidate', 'authorizationCode'].includes(k)
                        ? '••••'
                        : k === 'details'
                          ? x.length
                          : k.startsWith('amount')
                            ? pesos(x)
                            : salida(x)}
                    </b>
                  </div>
                ))}
                <p>
                  {asyncMode ? 'Respuesta por webhook' : 'Respuesta directa'}
                  {consulta ? ' · ' + motivo : ''}
                </p>
                <div className="cc-flex">
                  <button
                    type="button"
                    disabled={espera}
                    className="cc-ghost"
                    onClick={() => revisar(null)}
                  >
                    Volver
                  </button>
                  <button type="button" disabled={espera} className="cc-primary" onClick={ejecutar}>
                    {espera
                      ? 'Esperando…'
                      : sim
                        ? 'Simular ahora'
                        : 'Confirmar ' + op.nombre.toLowerCase() + ' en UAT'}
                  </button>
                </div>
                {espera && <p role="status">Espera la respuesta. No repitas el envío.</p>}
              </div>
            )}
          </article>
          <div ref={foco} tabIndex={-1} aria-live="polite">
            {error && (
              <p role="alert" className="cc-danger">
                {error}
              </p>
            )}
            {respuesta && (
              <article className="cc-card cc-result">
                <div className="cc-kicker">
                  {respuesta.origen} · {catalogo[respuesta.clave]?.nombre} ·{' '}
                  {fecha(respuesta.fecha)}
                </div>
                {respuesta.ticket && (
                  <p>
                    {respuesta.intento && 'Intento ' + respuesta.intento + ' · '}
                    Ticket {respuesta.ticket}
                  </p>
                )}
                {respuesta.monto_solicitado != null && (
                  <p>Monto solicitado {pesos(respuesta.monto_solicitado)}</p>
                )}
                {respuesta.operacion_solicitada != null && (
                  <p>Comprobante solicitado {respuesta.operacion_solicitada || 'más reciente'}</p>
                )}
                <Lectura resultado={respuesta.resultado} />
                {respuesta.aviso && (
                  <>
                    <h3>Aviso recibido · pendiente de conciliación</h3>
                    <Lectura resultado={respuesta.aviso} />
                  </>
                )}
                {!!respuesta.terminales?.length && (
                  <p>Elige el terminal en el selector de arriba.</p>
                )}
                {respuesta.clave === 'sale' && (
                  respuesta.origen === 'UAT' && ['APROBADA_POS', 'RECUPERADA_POS'].includes(respuesta.resultado.estado) ? (
                    <div className="cc-cierre-comercial" role="status">
                      <b>{respuesta.resultado.cierreComercial?.estado === 'CONFIRMADA'
                        ? 'Venta registrada en SmartPOS'
                        : 'Cierre comercial pendiente'}</b>
                      {respuesta.resultado.cierreComercial?.venta && (
                        <p>Venta {respuesta.resultado.cierreComercial.venta} · Intento {respuesta.resultado.cierreComercial.intento} · {pesos(respuesta.resultado.cierreComercial.total)}</p>
                      )}
                      <p>{respuesta.resultado.cierreComercial?.mensaje ??
                        'Consulta Cloud y confirma el registro comercial sin repetir SALE.'}</p>
                      {respuesta.resultado.cierreComercial?.estado !== 'CONFIRMADA' && (
                        <button type="button" className="cc-primary" disabled={espera || !!revision} onClick={confirmarComercial}>
                          {espera ? 'Verificando…' : 'Confirmar venta en SmartPOS'}
                        </button>
                      )}
                    </div>
                  ) : (
                    <p>El resultado del terminal se registra por separado del cierre comercial y del inventario.</p>
                  )
                )}
                {['ENVIADA', 'INCIERTO', 'EN_PROCESO', 'INCONSISTENTE'].includes(
                  respuesta.resultado.estado,
                ) && (
                  <>
                    <p>Conserva el folio y evita repetir la operación.</p>
                    {respuesta.resultado.idPosTxs && respuesta.clave === 'sale' && (
                      <button
                        type="button"
                        className="cc-ghost"
                        onClick={() => limpiar('cloud', { idPosTxs: respuesta.resultado.idPosTxs })}
                      >
                        Consultar en Cloud
                      </button>
                    )}
                  </>
                )}
                {respuesta.clave === 'sale' && respuesta.resultado.estado === 'APROBADA_POS' && respuesta.resultado.idPosTxs && (
                  <button type="button" className="cc-ghost" disabled={espera || !!revision}
                    onClick={() => limpiar('cloud', { idPosTxs: respuesta.resultado.idPosTxs })}>
                    Consultar en Cloud · solo lectura
                  </button>
                )}
                <small>
                  Folio {respuesta.folio}
                  {respuesta.motivo && ' · ' + respuesta.motivo}
                </small>
                <Ficha registro={respuesta} operacion={catalogo[respuesta.clave]} />
              </article>
            )}
          </div>
        </div>
      </div>
      <article className="cc-card cc-history">
        <h2>Historial del terminal</h2>
        <p>
          {total} solicitudes · {Object.keys(panel.conteo).length} operaciones distintas ·{' '}
          {panel.origen}
        </p>
        <label>
          Filtrar las últimas 50 solicitudes
          <select value={filtro} onChange={(e) => setFiltro(e.target.value)}>
            <option value="">Todas</option>
            {panel.catalogo.map((x) => (
              <option key={x.clave} value={x.clave}>
                {x.nombre} ({panel.conteo[x.clave] ?? 0})
              </option>
            ))}
          </select>
        </label>
        {panel.historial
          .filter((i) => !filtro || i.clave === filtro)
          .map((item) => (
            <button
              type="button"
              key={item.folio}
              disabled={espera || !!revision}
              className="cc-row"
              onClick={() => {
                limpiar(item.clave)
                mostrar(item)
                requestAnimationFrame(() => foco.current?.focus())
              }}
            >
              <span>{fecha(item.fecha)}</span>
              <strong>{catalogo[item.clave].nombre}</strong>
              <span>
                {textos[item.resultado.estado] ?? item.resultado.estado}
                {item.resultado.cierreComercial?.estado === 'CONFIRMADA' ? ' · Registrada en SmartPOS' : ''}
                {item.resultado.cierreComercial?.estado === 'PENDIENTE' ? ' · Cierre pendiente' : ''}
                {item.aviso ? ' · aviso' : ''}
              </span>
            </button>
          ))}
      </article>
    </section>
  )
}
