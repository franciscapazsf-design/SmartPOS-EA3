import { useState } from 'react'
import EvidenciasValidacion from './EvidenciasValidacion'


const estados = [
  {
    codigo: 'APROBADO',
    descripcion: 'El intento registra un resultado aprobado.',
  },
  {
    codigo: 'CREADO',
    descripcion: 'Intento registrado y pendiente de procesamiento.',
  },
  {
    codigo: 'EN_PROCESO',
    descripcion: 'La operación está en ejecución.',
  },
  {
    codigo: 'VERIFICACION_PENDIENTE',
    descripcion: 'Es necesario verificar el resultado antes de continuar.',
  },
]

const formatoMonto = (monto) => {
  if (monto == null || monto === '') return '\u2014'
  const numero = Number(monto)
  if (!Number.isFinite(numero)) return '\u2014'

  return new Intl.NumberFormat('es-CL', {
    style: 'currency',
    currency: 'CLP',
    maximumFractionDigits: 0,
  }).format(numero)
}

const formatoFecha = (fecha) => {
  if (!fecha) return '\u2014'
  const valor = new Date(fecha)
  if (Number.isNaN(valor.getTime())) return '\u2014'

  const partes = new Intl.DateTimeFormat('en-GB', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
    timeZone: 'America/Santiago',
  }).formatToParts(valor)

  const obtener = (tipo) =>
    partes.find((parte) => parte.type === tipo)?.value ?? ''

  return `${obtener('day')}/${obtener('month')}/${obtener('year')} ${obtener('hour')}:${obtener('minute')}`
}

const estiloEstado = (estado) => ({
  display: 'inline-block',
  padding: '6px 10px',
  borderRadius: 8,
  fontWeight: 700,
  fontSize: 12,
  whiteSpace: 'nowrap',
  backgroundColor: estado === 'APROBADO' ? '#dcfce7' : '#eaf0f8',
  color: estado === 'APROBADO' ? '#166534' : '#334155',
})

export default function SeguimientoPagos() {
  const [ventaId, setVentaId] = useState('')
  const [intentos, setIntentos] = useState([])
  const [cargando, setCargando] = useState(false)
  const [error, setError] = useState('')
  const [consultado, setConsultado] = useState(false)
  const [detalle, setDetalle] = useState(null)
  const [cargandoDetalle, setCargandoDetalle] = useState(false)
  const [errorDetalle, setErrorDetalle] = useState('')
  const [resultadoRF08, setResultadoRF08] = useState(null)
  const [cargandoRF08, setCargandoRF08] = useState(false)
  const [errorRF08, setErrorRF08] = useState('')



  async function ejecutarSimulacionRF08(escenario) {
    if (
      !detalle ||
      detalle.estado !== 'VERIFICACION_PENDIENTE' ||
      cargandoRF08
    ) return

    setCargandoRF08(true)
    setResultadoRF08(null)
    setErrorRF08('')

    try {
      const url = (
        `/api-pruebas/pagos/intentos/${detalle.id}` +
        `/simulacion-rf08?escenario=${escenario}`
      )

      const respuesta = await fetch(url, { method: 'GET' })
      const datos = await respuesta.json()

      if (!respuesta.ok) {
        throw new Error(
          datos.detail || `Error HTTP ${respuesta.status}`
        )
      }

      if (
        datos.modo !== 'SIMULACION_LOCAL' ||
        Number(datos.intento_id) !== Number(detalle.id) ||
        datos.pago_aprobado !== false
      ) {
        throw new Error('Respuesta de simulacion inesperada.')
      }

      setResultadoRF08(datos)
    } catch (error) {
      setErrorRF08(error.message || 'Error de simulacion.')
    } finally {
      setCargandoRF08(false)
    }
  }

  async function verDetalle(intentoId) {
    if (!Number.isSafeInteger(intentoId) || intentoId <= 0) {
      setErrorDetalle('Identificador de intento no valido.')
      return
    }

    setDetalle(null)
    setResultadoRF08(null)
    setErrorRF08('')
    setErrorDetalle('')
    setCargandoDetalle(true)

    try {
      const respuesta = await fetch(
        `/api-pruebas/pagos/intentos/${intentoId}`,
        { method: 'GET' }
      )

      if (!respuesta.ok) {
        throw new Error(
          `No fue posible consultar el detalle (HTTP ${respuesta.status}).`
        )
      }

      const datos = await respuesta.json()

      if (!datos || typeof datos !== 'object' || Array.isArray(datos)) {
        throw new Error('Formato de detalle inesperado.')
      }

      setDetalle(datos)
    } catch (error) {
      setErrorDetalle(error.message || 'Error al consultar el detalle.')
    } finally {
      setCargandoDetalle(false)
    }
  }

  async function consultarIntentos(evento) {
    evento.preventDefault()

    const id = Number(ventaId)

    if (!Number.isSafeInteger(id) || id <= 0) {
      setError('Ingresa un ID de venta válido.')
      setIntentos([])
      setConsultado(false)
      return
    }

    setDetalle(null)
    setResultadoRF08(null)
    setErrorRF08('')
    setErrorDetalle('')
    setCargando(true)
    setError('')
    setConsultado(false)
    setIntentos([])

    try {
      const respuesta = await fetch(
        `/api-pruebas/pagos/ventas/${id}/intentos`,
        { method: 'GET' }
      )

     if (!respuesta.ok) {
  if (respuesta.status === 404) {
    throw new Error(
      `No se encontraron intentos de pago para la venta N.º ${id}.`
    )
  }

  throw new Error(
    `No fue posible consultar los intentos (HTTP ${respuesta.status}).`
  )
}

      const datos = await respuesta.json()

      const lista = Array.isArray(datos)
        ? datos
        : datos && typeof datos === 'object' && !Array.isArray(datos)
          && (datos.id != null || datos.intento_id != null)
          ? [datos]
          : null

      if (!lista) {
        throw new Error('El servidor devolvió un formato inesperado.')
      }

      setIntentos(lista)
      setConsultado(true)
    } catch (err) {
      setError(err.message || 'Error al consultar los intentos.')
    } finally {
      setCargando(false)
    }
  }

  return (
    <>
      <div className="bienvenida" style={{ padding: "20px 24px" }}>
        <div>
          <h1 style={{ color: '#ffffff', textAlign: 'left', fontSize: '25px' }}>
            Seguimiento de Pagos
          </h1>
          <p style={{ color: '#e8f4f7', textAlign: 'left' }}>
            Control y seguimiento de operaciones SmartPOS.
          </p>
        </div>
      </div>

      <section className="panel">
        <div className="panel-titulo">
          <h2>Consultar intentos de pago</h2>
        </div>

        <p style={{ textAlign: 'left' }}>
          Ingresa el identificador de una venta para revisar
          sus intentos de pago en el entorno de pruebas.
        </p>

        <form
          onSubmit={consultarIntentos}
          style={{
            display: 'flex',
            gap: 12,
            flexWrap: 'wrap',
            alignItems: 'center',
            marginTop: 20,
            marginBottom: 16,
          }}
        >
          <input
            type="number"
            min="1"
            step="1"
            placeholder="ID de venta"
            aria-label="ID de venta"
            value={ventaId}
            onChange={(e) => setVentaId(e.target.value)}
            style={{
              padding: '12px 14px',
              border: '1px solid #d6dce5',
              borderRadius: 10,
              font: 'inherit',
              maxWidth: 240,
              width: '100%',
            }}
          />

          <button
            type="submit"
            disabled={cargando}
            style={{
              padding: '12px 20px',
              border: 0,
              borderRadius: 10,
              font: 'inherit',
              fontWeight: 600,
              backgroundColor: '#167d6a',
              color: '#ffffff',
              opacity: cargando ? 0.55 : 1,
              cursor: cargando ? 'wait' : 'pointer',
            }}
          >
            {cargando ? 'Consultando...' : 'Consultar'}
          </button>
        </form>

        <p className="subtitulo" style={{ textAlign: 'left' }}>
          Consulta de solo lectura conectada al backend de pruebas.
        </p>

        {error && (
          <p role="alert" style={{ color: '#b42318', textAlign: 'left' }}>
            {error}
          </p>
        )}

        {consultado && intentos.length === 0 && (
          <p style={{ textAlign: 'left', marginTop: 18 }}>
            No se encontraron intentos de pago para esta venta.
          </p>
        )}

        {consultado && intentos.length > 0 && (
          <div style={{ overflowX: 'auto', marginTop: 20 }}>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr>
                  {[
                    'ID intento',
                    'ID venta',
                    'Monto',
                    'Estado',
                    'ID transacci\u00f3n',
                    'Fecha',
                    'Acciones',
                  ].map((titulo) => (
                    <th
                      key={titulo}
                      style={{
                        padding: 12,
                        borderBottom: '1px solid #e1e5eb',
                        textAlign: 'left',
                        whiteSpace: 'nowrap',
                      }}
                    >
                      {titulo}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {intentos.map((intento, indice) => (
                  <tr key={intento.id ?? intento.intento_id ?? indice}>
                    <td style={{ padding: 12 }}>
                      {intento.id ?? intento.intento_id ?? '\u2014'}
                    </td>
                    <td style={{ padding: 12 }}>
                      {intento.venta_id ?? '\u2014'}
                    </td>
                    <td style={{ padding: 12, whiteSpace: 'nowrap' }}>
                      {formatoMonto(intento.monto)}
                    </td>
                    <td style={{ padding: 12 }}>
                      <span style={estiloEstado(intento.estado)}>
                        {intento.estado ?? 'Sin estado'}
                      </span>
                    </td>
                    <td style={{ padding: 12 }}>
                      {intento.id_transaccion_getnet ?? '\u2014'}
                    </td>
                    <td style={{ padding: 12, whiteSpace: 'nowrap' }}>
                      {formatoFecha(intento.fecha_creacion)}
                    </td>
                    <td style={{ padding: 12 }}>
                      <button
                        type="button"
                        onClick={() => verDetalle(
                          Number(intento.id ?? intento.intento_id)
                        )}
                        disabled={cargandoDetalle}
                        style={{
                          padding: '8px 12px',
                          border: '1px solid #cbd5e1',
                          borderRadius: 8,
                          background: '#ffffff',
                          color: '#164e63',
                          fontWeight: 600,
                          cursor: cargandoDetalle ? 'wait' : 'pointer',
                          whiteSpace: 'nowrap',
                        }}
                      >
                        Ver detalle
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {cargandoDetalle && (
          <p style={{ textAlign: 'left' }}>Cargando detalle...</p>
        )}

        {errorDetalle && (
          <p role="alert" style={{ color: '#b42318', textAlign: 'left' }}>
            {errorDetalle}
          </p>
        )}

        {detalle && (
          <div style={{
            marginTop: 22,
            padding: 20,
            border: '1px solid #dbe3ed',
            borderRadius: 12,
            textAlign: 'left',
          }}>
            <div style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              gap: 12,
              flexWrap: 'wrap',
            }}>
              <h3>Detalle del intento #{detalle.id}</h3>
              <button
                type="button"
                onClick={() => setDetalle(null)}
                aria-label="Cerrar detalle"
              >
                Cerrar
              </button>

              {detalle.estado === 'VERIFICACION_PENDIENTE' && (
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  {[
                    ['coincide', 'Datos coincidentes'],
                    ['monto_distinto', 'Monto diferente'],
                    ['ticket_distinto', 'Ticket diferente'],
                  ].map(([codigo, etiqueta]) => (
                    <button
                      key={codigo}
                      type="button"
                      disabled={cargandoRF08}
                      onClick={() => ejecutarSimulacionRF08(codigo)}
                      style={{
                        padding: '9px 12px',
                        backgroundColor: '#167d6a',
                        color: '#ffffff',
                        border: 0,
                        borderRadius: 8,
                        fontWeight: 600,
                        cursor: cargandoRF08 ? 'wait' : 'pointer',
                        opacity: cargandoRF08 ? 0.6 : 1,
                      }}
                    >
                      {etiqueta}
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
              gap: 18,
              marginTop: 20,
            }}>
              {[
                ['ID intento', detalle.id],
                ['ID venta', detalle.venta_id],
                ['Monto', formatoMonto(detalle.monto)],
                ['Estado', detalle.estado],
                ['ID transacción', detalle.id_transaccion_getnet],
                ['Clave de idempotencia', detalle.clave_idempotencia],
                ['Fecha de creación', formatoFecha(detalle.fecha_creacion)],
                ['Última actualización', formatoFecha(detalle.fecha_actualizacion)],
              ].map(([etiqueta, valor]) => (
                <div key={etiqueta} style={{ overflowWrap: 'anywhere' }}>
                  <div style={{
                    color: '#64748b',
                    fontSize: 13,
                    marginBottom: 6,
                  }}>
                    {etiqueta}
                  </div>
                  <strong>{valor ?? '\u2014'}</strong>
                </div>
              ))}
            </div>

            {cargandoRF08 && (
              <p role="status">Procesando simulacion local...</p>
            )}

            {errorRF08 && (
              <p role="alert" style={{ color: '#b42318' }}>
                {errorRF08}
              </p>
            )}

            {resultadoRF08 && (
              <div
                role="status"
                style={{
                  marginTop: 20,
                  padding: 18,
                  borderRadius: 10,
                  border: '1px solid #bfdbfe',
                  backgroundColor: '#eff6ff',
                  color: '#1e3a8a',
                }}
              >
                <h4>RF08 - Resultado de simulacion FastAPI</h4>
                <p>Escenario: {resultadoRF08.escenario}</p>
                <p>
                  Resultado: <strong>
                    {resultadoRF08.resultado_simulacion}
                  </strong>
                </p>
                <p>
                  Identidad: {
                    resultadoRF08.validaciones.identidad_validada
                      ? 'Coincide' : 'No coincide'
                  }
                </p>
                <p>
                  Monto: {
                    resultadoRF08.validaciones.monto_validado
                      ? 'Coincide' : 'No coincide'
                  }
                </p>
                <p>
                  Ticket: {
                    resultadoRF08.validaciones.ticket_validado
                      ? 'Coincide' : 'No coincide'
                  }
                </p>
                <p>
                  Pago aprobado: No
                </p>
                 <small>{resultadoRF08.mensaje}</small>
              </div>
            )}
          </div>
        )}

      </section>

      <EvidenciasValidacion intento={detalle} />

      <section className="panel" style={{ marginTop: 24 }}>
        <div className="panel-titulo">
          <h2>Estados de los pagos</h2>
        </div>

        <div style={{
          display: 'grid',
          gap: 14,
          marginTop: 18,
        }}>
          {estados.map((estado) => (
            <div
              key={estado.codigo}
              style={{
                border: '1px solid #e1e5eb',
                borderRadius: 12,
                padding: 18,
                textAlign: 'left',
              }}
            >
              <strong>{estado.codigo}</strong>
              <p style={{ marginTop: 8 }}>
                {estado.descripcion}
              </p>
            </div>
          ))}
        </div>
      </section>
    </>
  )
}