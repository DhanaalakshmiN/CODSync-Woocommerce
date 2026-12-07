import { sampleOverview } from './sampleOverview'

const courier = { name: 'Delhivery', display_name: 'Delhivery', connection_status: 'Connected', is_active: 1, parcel_count: 48 }
const order = {
  order_id: 'WC-1042', date: '2026-12-04', customer: 'Asha Rao', amount: 1480, cod_amount: 1480,
  order_currency: 'INR', payment_mode: 'COD', delivery_status: 'Delivered', cod_status: 'Collected',
  reconciliation_status: 'Mismatch', courier: courier.name, awb: 'AWB1042', difference: -80,
  expected: 1400, actual: 1320, expected_settlement: 1400, actual_settlement: 1320, settlement_batch: 'REM-0028', status: 'Short-paid', batch: 'REM-0028',
}
const exception = {
  name: 'EX-014', type: 'Short payment', order_id: order.order_id, courier: courier.name,
  awb: order.awb, age_days: 4, impact: -80, detail: 'The payout was 80 below the expected net.',
  stage: 'Open', status: 'Open',
}
const settlement = { ...sampleOverview.recent_settlements[0], source: 'Excel', utr: 'UTR-0028' }

function list(rows, query, counts = {}, stats = {}) {
  const { page = 1, page_size = 20, search } = query
  const term = (search || '').trim().toLowerCase()
  const matches = rows.filter(row => !term || Object.values(row).some(value => String(value).toLowerCase().includes(term)))
  return { rows: matches.slice((page - 1) * page_size, page * page_size), total: matches.length, page, page_size, counts, stats }
}

export function demoCall(fn, args = {}) {
  const responses = {
    boot: { store_name: 'Sample store', open_exception_count: 1, tolerance: 1 },
    global_search: [order, settlement].flatMap((record) => {
      const id = record.order_id || record.batch
      const type = record.order_id ? 'Order' : 'Settlement'
      const path = record.order_id ? 'orders' : 'settlements'
      return [id, record.awb, record.utr].some(value => value?.toLowerCase().includes((args.q || '').toLowerCase()))
        ? [{ type, label: id, route: `/${path}/${id}` }] : []
    }),
    couriers: [courier],
    overview: { ...sampleOverview, open_exceptions: { rows: [exception], total_open: 1 } },
    orders: list([order], args, { All: 1, COD: 1, Prepaid: 0 }),
    order_detail: {
      header: { ...order, placed_at: order.date, channel: 'WooCommerce', badges: order },
      actions: [], settlement: null, activity: [], customer: { name: order.customer },
      shipment: order, journey: [{ key: 'delivered', title: 'Delivered', state: 'done', lines: [order.date, order.awb] }],
    },
    shipments: list([order], args, { All: 1, Delivered: 1 }),
    shipment_detail: { ...order, tracking_events: [{ status: 'Delivered', event_time: '2026-12-04 14:10:00', location: 'Bengaluru' }] },
    reconciliation: { ...list([order], args, { All: 1, 'Short-paid': 1 }, { net_difference: -80 }), cards: {} },
    remittance_batches: [{ ...settlement, name: settlement.batch }],
    deduction_patterns: { rows: [], patterns: [], total: 0 },
    courier_performance: { rows: [] },
    settlements: list([settlement], args, { All: 1, Reconciled: 1 }, { settled_30d: settlement.net, batches_30d: 1, orders_30d: settlement.orders, deductions_30d: settlement.deductions }),
    settlement_detail: {
      ...settlement, totals: { cod: 31900, net: 30420, deductions: 1480, difference: -80 },
      lines: [{ ...order, row_no: 1, net: 1320, deductions: 160, status: 'Mismatch' }],
    },
    import_preview: {
      file: { name: 'sample-settlement.csv', size_kb: 1 },
      headers: ['AWB', 'Net Paid'],
      fields: ['awb', 'net_paid'],
      mapping: [{ header: 'AWB', field: 'awb' }, { header: 'Net Paid', field: 'net_paid' }],
      mapping_source: 'detected', preview: [{ awb: order.awb, net_paid: 1320 }],
      row_count: 1, valid_count: 1, batches: [settlement.batch], duplicate_batches: [],
      rows: [{ row: 1, awb: order.awb, order: order.order_id, cod_amount: 1480, deductions: 160, net: 1320, validation: 'Matched' }],
      totals: { cod: 1480, deductions: 160, net: 1320 },
      tiles: { matched: 1, awb_not_found: 0, duplicate: 0, invalid: 0 },
    },
    exceptions: list([exception], { ...args, ...args.filters }, { All: 1, Open: 1 }),
    exception_detail: {
      header: exception, expected: order.expected, actual: order.actual, difference: order.difference,
      activity: [], resolution_options: [], kv: [{ label: 'Shipment', value: order.awb }],
      dispute: { status: 'Not raised', suggested_claim: 80, log: [] },
    },
    reports_list: [
      { name: 'WC COD Aging', description: 'Delivered COD awaiting payout.', filters: ['courier'] },
      { name: 'WC Courier Outstanding', description: 'Collections and outstanding payouts by courier.', filters: ['courier'] },
      { name: 'WC Payout Reconciliation', description: 'Expected payout compared with amount received.', filters: ['courier', 'from_date', 'to_date'] },
      { name: 'WC Unmatched Payout Lines', description: 'Payout lines with no matched order.', filters: ['courier', 'from_date', 'to_date'] },
    ],
    run_report: { columns: [{ key: 'courier', label: 'Courier' }, { key: 'balance', label: 'Outstanding', type: 'Currency' }], rows: [{ courier: courier.name, balance: 1480 }] },
    settings: {
      store: { platform: 'WooCommerce', store_name: 'Sample store', store_url: 'https://store.example', woo_api_version: 'wc/v3', enabled: true, default_payout_cycle_days: 7 },
      saved: {}, status: {}, courier_mapping: [], couriers: [courier.name], can_edit: false,
    },
    sync_log: { rows: [], total: 0, operations: [] },
  }
  if (!(fn in responses)) throw new Error('This action requires a live WooCommerce connection.')
  return structuredClone(responses[fn])
}
