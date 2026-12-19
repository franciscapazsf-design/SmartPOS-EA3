import { useEffect, useState } from 'react'

export default function ResumenPagosDashboard() {
  const [ventaId, setVentaId] = useState('1')
  const [resultado, setResultado] = useState(null)
  const [cargando, setCargando] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    return () => {}
  }, [])

  async function consultarPagos(evento) {
    evento.preventDefault()

    const id = Number(ventaId)

    if (!Number.isSafeInteger(id) || id <= 0) {
      setError('Ingresa un ID de venta valido.')
      setResultado(null)
      return
    }

    setCargando(true)
    setError('')
    setResultado(null)

    try {
      const respuesta = await fetch(
        `/api-pruebas/pagos/ventas/${id}/intentos`,
        { method: 'GET' }
      )

      if (!respuesta.ok) {
        throw new Error(`Error HTTP ${respuesta.status}`)
      }

      const datos = await respuesta.json()

      const intentos = Array.isArray(datos)
        ? datos
        : datos && typeof datos === 'object'
          ? [datos]
          : null

      if (!intentos) {
        throw new Error('Formato de respuesta inesperado.')
      }

      setResultado({
        total: intentos.length,
        aprobados: intentos.filter(
          (intento) => intento.estado === 'APROBADO'
        ).length,
      })
    } catch (e) {
      setError(`No fue posible consultar los pagos: ${e.message}`)
    } finally {
      setCargando(false)
    }
  }

  return (
    <section className="panel">
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        gap: 16,
        flexWrap: 'wrap',
        marginBottom: 12,
      }}>
        <h2 style={{
          margin: 0,
          display: 'flex',
          alignItems: 'center',
          gap: 10,
        }}>
          <span aria-hidden="true">💳</span>
          Resumen de pagos
        </h2>

        <span style={{
          padding: '7px 12px',
          borderRadius: 999,
          background: '#e0f2fe',
          color: '#075985',
          fontSize: 11,
          fontWeight: 700,
          letterSpacing: '0.04em',
        }}>
          PRUEBAS · SOLO LECTURA
        </span>
      </div>

      <p style={{
        margin: '0 0 22px',
        color: '#64748b',
        textAlign: 'left',
      }}>
        Consulta los intentos de pago asociados a una venta
        del entorno de pruebas.
      </p>

      <form
        onSubmit={consultarPagos}
        style={{
          display: 'flex',
          gap: 12,
          alignItems: 'flex-end',
          flexWrap: 'wrap',
          marginBottom: 24,
        }}
      >
        <label style={{
          display: 'flex',
          flexDirection: 'column',
          gap: 8,
          flex: '1 1 180px',
          maxWidth: 320,
          fontWeight: 600,
          fontSize: 13,
          color: '#334155',
        }}>
          ID de venta
          <input
            type="number"
            min="1"
            step="1"
            value={ventaId}
            onChange={(e) => setVentaId(e.target.value)}
            style={{
              padding: '12px 14px',
              border: '1px solid #cbd5e1',
              borderRadius: 10,
              fontSize: 14,
              background: '#ffffff',
            }}
          />
        </label>

        <button
          type="submit"
          disabled={cargando}
          style={{
            padding: '12px 20px',
            border: 'none',
            borderRadius: 10,
            background: cargando ? '#94a3b8' : '#164e63',
            color: '#ffffff',
            fontWeight: 700,
            cursor: cargando ? 'wait' : 'pointer',
          }}
        >
          {cargando ? 'Consultando...' : 'Consultar pagos'}
        </button>
      </form>

      {error && (
        <p role="alert" style={{
          color: '#b42318',
          textAlign: 'left',
        }}>
          {error}
        </p>
      )}

      {resultado && (
        <div style={{
          display: 'grid',
          gridTemplateColumns:
            'repeat(auto-fit, minmax(190px, 1fr))',
          gap: 16,
        }}>
          <div style={{
            padding: 22,
            borderRadius: 14,
            border: '1px solid #e2e8f0',
            background: '#f8fafc',
          }}>
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: 10,
              color: '#475569',
              fontSize: 13,
            }}>
              <span aria-hidden="true">??</span>
              Intentos encontrados
            </div>
            <div style={{
              fontSize: 34,
              fontWeight: 800,
              color: '#0f172a',
              marginTop: 12,
            }}>
              {resultado.total}
            </div>
          </div>

          <div style={{
            padding: 22,
            borderRadius: 14,
            border: '1px solid #bbf7d0',
            background: '#f0fdf4',
          }}>
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: 10,
              color: '#166534',
              fontSize: 13,
            }}>
              <span aria-hidden="true">?</span>
              Intentos aprobados
            </div>
            <div style={{
              fontSize: 34,
              fontWeight: 800,
              color: '#166534',
              marginTop: 12,
            }}>
              {resultado.aprobados}
            </div>
          </div>
        </div>
      )}

      <p style={{
        marginTop: 18,
        marginBottom: 0,
        fontSize: 12,
        color: '#64748b',
        textAlign: 'left',
      }}>
        Los resultados corresponden exclusivamente a la venta
        consultada y no se suman a los indicadores del backend principal.
      </p>
    </section>
  )
}
