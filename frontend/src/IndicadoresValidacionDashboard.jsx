import { useEffect, useState } from 'react'

const API =
  '/api-pruebas/evidencias-validacion/resumen/indicadores'

const nombresEscenarios = {
  coincide: 'Datos coincidentes',
  monto_distinto: 'Monto diferente',
  ticket_distinto: 'Ticket diferente',
}

const estiloTarjeta = {
  padding: 20,
  border: '1px solid #e2e8f0',
  borderRadius: 14,
  background: '#f8fafc',
  textAlign: 'left',
}

const estiloGrilla = {
  display: 'grid',
  gridTemplateColumns:
    'repeat(auto-fit, minmax(190px, 1fr))',
  gap: 16,
}

function porcentaje(cantidad, total) {
  return total > 0
    ? (cantidad / total) * 100
    : 0
}

function formatoPorcentaje(valor) {
  return valor.toLocaleString('es-CL', {
    maximumFractionDigits: 1,
  }) + ' %'
}

function Tarjeta({ titulo, valor, color = '#164e63' }) {
  return (
    <div style={estiloTarjeta}>
      <div style={{ color: '#475569', fontSize: 13 }}>
        {titulo}
      </div>

      <div style={{
        fontSize: 34,
        fontWeight: 800,
        color,
        marginTop: 12,
      }}>
        {valor}
      </div>
    </div>
  )
}

function Barra({ nombre, cantidad, total, color }) {
  const valor = porcentaje(cantidad, total)

  return (
    <div style={{ marginBottom: 16 }}>
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        gap: 12,
        marginBottom: 8,
        fontSize: 14,
      }}>
        <span>{nombre}</span>

        <strong>
          {cantidad} ({formatoPorcentaje(valor)})
        </strong>
      </div>

      <div style={{
        height: 12,
        background: '#e2e8f0',
        borderRadius: 999,
        overflow: 'hidden',
      }}>
        <div style={{
          width: `${valor}%`,
          height: '100%',
          background: color,
          borderRadius: 999,
        }} />
      </div>
    </div>
  )
}

export default function IndicadoresValidacionDashboard() {

  const [datos, setDatos] = useState(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [actualizacion, setActualizacion] = useState(0)
  const [fechaConsulta, setFechaConsulta] = useState(null)

  useEffect(() => {

    const controlador = new AbortController()

    async function cargarIndicadores() {

      setCargando(true)
      setError('')
      setDatos(null)

      try {

        const respuesta = await fetch(API, {
          method: 'GET',
          signal: controlador.signal,
          cache: 'no-store',
        })

        if (!respuesta.ok) {
          throw new Error(
            `Error HTTP ${respuesta.status}`
          )
        }

        const resultado = await respuesta.json()

        if (
          !resultado ||
          !Number.isSafeInteger(resultado.total_evidencias) ||
          resultado.total_evidencias < 0 ||
          !Number.isSafeInteger(resultado.escenarios_distintos)
        ) {
          throw new Error('Formato de indicadores inesperado.')
        }

        for (const campo of [
          'por_escenario',
          'por_resultado',
          'por_origen',
        ]) {

          const grupo = resultado[campo]

          if (
            !grupo ||
            typeof grupo !== 'object' ||
            Array.isArray(grupo)
          ) {
            throw new Error('Distribucion de datos invalida.')
          }

          const cantidades = Object.values(grupo)

          if (
            !cantidades.every(
              n => Number.isSafeInteger(n) && n >= 0
            ) ||
            cantidades.reduce((a, b) => a + b, 0) !==
              resultado.total_evidencias
          ) {
            throw new Error('Indicadores inconsistentes.')
          }
        }

        if (
          Object.keys(resultado.por_escenario).length !==
          resultado.escenarios_distintos
        ) {
          throw new Error('Cantidad de escenarios inconsistente.')
        }

        if (!controlador.signal.aborted) {
          setDatos(resultado)
          setFechaConsulta(new Date())
        }

      } catch (err) {

        if (!controlador.signal.aborted) {
          setError(
            err.message ||
            'No fue posible consultar los indicadores.'
          )
        }

      } finally {

        if (!controlador.signal.aborted) {
          setCargando(false)
        }
      }
    }

    cargarIndicadores()

    return () => controlador.abort()

  }, [actualizacion])

  const total = datos?.total_evidencias ?? 0

  const coincidencias =
    datos?.por_resultado?.COINCIDENCIA_SIMULADA ?? 0

  const inconsistencias =
    datos?.por_resultado?.INCONSISTENCIA_SIMULADA ?? 0

  const simulados =
    datos?.por_origen?.SIMULADO ?? 0

  const uat =
    datos?.por_origen?.UAT ?? 0

  const pctCoincidencias =
    porcentaje(coincidencias, total)

  const pctInconsistencias =
    porcentaje(inconsistencias, total)

  return (
    <section
      className="panel"
      style={{ marginTop: 24, textAlign: 'left' }}
    >

      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: 12,
      }}>

        <h2>Indicadores de validación C2C</h2>

        <span style={{
          background: '#e0f2fe',
          color: '#075985',
          padding: '7px 12px',
          borderRadius: 999,
          fontSize: 11,
          fontWeight: 700,
        }}>
          PRUEBAS · SOLO LECTURA
        </span>

      </div>

      <p style={{ color: '#64748b' }}>
        Resumen de evidencias de validación técnica
        registradas en PostgreSQL.
      </p>

      <button
        type="button"
        disabled={cargando}
        onClick={() => setActualizacion(n => n + 1)}
        style={{
          padding: '10px 16px',
          border: 0,
          borderRadius: 8,
          background: '#164e63',
          color: '#ffffff',
          fontWeight: 600,
          marginBottom: 20,
          opacity: cargando ? 0.6 : 1,
        }}
      >
        {cargando ? 'Consultando...' : 'Actualizar indicadores'}
      </button>

      {cargando && (
        <p role="status">
          Consultando evidencias persistidas...
        </p>
      )}

      {error && (
        <p role="alert" style={{ color: '#b42318' }}>
          {error}
        </p>
      )}

      {datos && (
        <>

          <div style={estiloGrilla}>

            <Tarjeta
              titulo="Evidencias registradas"
              valor={total}
            />

            <Tarjeta
              titulo="Escenarios distintos"
              valor={datos.escenarios_distintos}
            />

            <Tarjeta
              titulo="Coincidencias simuladas"
              valor={coincidencias}
              color="#167d6a"
            />

            <Tarjeta
              titulo="Inconsistencias simuladas"
              valor={inconsistencias}
              color="#b7791f"
            />

          </div>

          <div style={{
            ...estiloTarjeta,
            marginTop: 20,
          }}>

            <h3>Distribución de resultados</h3>

            <div style={{
              display: 'flex',
              gap: 28,
              alignItems: 'center',
              flexWrap: 'wrap',
            }}>

              <div
                role="img"
                aria-label={
                  `${coincidencias} coincidencias, ` +
                  `${inconsistencias} inconsistencias`
                }
                style={{
                  width: 150,
                  height: 150,
                  borderRadius: '50%',
                  display: 'grid',
                  placeItems: 'center',
                  background: total > 0
                    ? `conic-gradient(
                        #167d6a 0% ${pctCoincidencias}%,
                        #e5a33d ${pctCoincidencias}%
                        ${pctCoincidencias + pctInconsistencias}%,
                        #cbd5e1 ${pctCoincidencias + pctInconsistencias}% 100%
                      )`
                    : '#e2e8f0',
                }}
              >
                <div style={{
                  width: 105,
                  height: 105,
                  background: '#f8fafc',
                  borderRadius: '50%',
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}>
                  <strong style={{ fontSize: 30 }}>
                    {total}
                  </strong>
                  <small>Evidencias</small>
                </div>
              </div>

              <div style={{ flex: '1 1 200px' }}>

                <Barra
                  nombre="Coincidencias simuladas"
                  cantidad={coincidencias}
                  total={total}
                  color="#167d6a"
                />

                <Barra
                  nombre="Inconsistencias simuladas"
                  cantidad={inconsistencias}
                  total={total}
                  color="#e5a33d"
                />

                {total > coincidencias + inconsistencias && (
                  <Barra
                    nombre="Otros resultados"
                    cantidad={
                      total - coincidencias - inconsistencias
                    }
                    total={total}
                    color="#94a3b8"
                  />
                )}

              </div>

            </div>

          </div>

          <div style={{
            ...estiloTarjeta,
            marginTop: 20,
          }}>

            <h3>Registros por escenario</h3>

            {Object.entries(datos.por_escenario)
              .sort(([a], [b]) => a.localeCompare(b))
              .map(([escenario, cantidad]) => (
                <Barra
                  key={escenario}
                  nombre={
                    nombresEscenarios[escenario] || escenario
                  }
                  cantidad={cantidad}
                  total={total}
                  color="#164e63"
                />
              ))}

            {total === 0 && (
              <p>No existen evidencias registradas.</p>
            )}

          </div>

          <h3 style={{ marginTop: 24 }}>
            Origen de las evidencias
          </h3>

          <div style={estiloGrilla}>

            <Tarjeta
              titulo="Origen SIMULADO"
              valor={simulados}
            />

            <Tarjeta
              titulo="Origen UAT"
              valor={uat}
            />

          </div>

          <p style={{
            color: '#64748b',
            fontSize: 13,
            marginTop: 20,
          }}>
            Se contabilizan todas las evidencias persistidas,
            incluidas las declaradas y las ejecuciones
            registradas por el backend.
            Los resultados simulados no representan
            aprobaciones ni rechazos financieros.
          </p>

          {fechaConsulta && (
            <small style={{ color: '#64748b' }}>
              Última consulta: {
                fechaConsulta.toLocaleString('es-CL', {
                  timeZone: 'America/Santiago',
                })
              }
            </small>
          )}

        </>
      )}

    </section>
  )
}
