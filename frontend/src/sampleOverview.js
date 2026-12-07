export const sampleOverview = {
  banner: [],
  kpis: {
    expected_cod: 248560, cod_orders: 384, collected_amount: 196420, delivered_count: 328,
    settled_amount: 164850, settled_orders: 259, pending_amount: 31570, pending_orders: 47,
    oldest_pending_days: 9, reconciled_pct: 63.5,
  },
  summary: { orders: 420, awb_assigned: 402, delivered: 328, cod_collected: 306, settled: 259, reconciled: 244 },
  status_table: [
    { status: 'Reconciled', orders: 244, cod_value: 157920, difference: 0 },
    { status: 'Pending', orders: 124, cod_value: 79340, difference: 0 },
    { status: 'Mismatch', orders: 10, cod_value: 6840, difference: 1260 },
    { status: 'Exception', orders: 6, cod_value: 4460, difference: 840 },
  ],
  open_exceptions: {
    total_open: 3,
    rows: [
      { name: 'EX-014', type: 'Short payment', order_id: 'Order #1042', courier: 'Delhivery', impact: 1260, age_days: 4 },
      { name: 'EX-013', type: 'Missing remittance', order_id: 'Order #1038', courier: 'Blue Dart', impact: 840, age_days: 6 },
      { name: 'EX-012', type: 'Unmatched payout', order_id: 'Order #1027', courier: 'Delhivery', impact: 590, age_days: 9 },
    ],
  },
  recent_settlements: [
    { batch: 'REM-0028', courier: 'Delhivery', date: '2026-12-04', orders: 48, net: 30420, status: 'Reconciled' },
    { batch: 'REM-0027', courier: 'Blue Dart', date: '2026-12-02', orders: 32, net: 19850, status: 'Reconciled' },
    { batch: 'REM-0026', courier: 'Delhivery', date: '2026-11-30', orders: 45, net: 27860, status: 'Pending' },
  ],
}
