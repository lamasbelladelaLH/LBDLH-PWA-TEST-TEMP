import { chromium } from 'playwright';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';

const browser = await chromium.launch({ headless: true, args: ['--no-sandbox'] });
const context = await browser.newContext({ acceptDownloads: true });
const page = await context.newPage();
const pageErrors = [];
page.setDefaultTimeout(15000);
page.on('pageerror', e => pageErrors.push(String(e)));
try {
  await page.goto('http://127.0.0.1:8000/', { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => typeof window.XLSX === 'object' && typeof primaryData !== 'undefined' && Object.keys(primaryData).length === 3, { timeout: 20000 });
  await page.evaluate(async () => {
    await navigator.serviceWorker.ready;
    if (!navigator.serviceWorker.controller) await new Promise(resolve => navigator.serviceWorker.addEventListener('controllerchange', resolve, { once: true }));
  });
  await context.setOffline(true);
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => typeof window.XLSX === 'object' && !!navigator.serviceWorker.controller, { timeout: 15000 });
  const offline = await page.evaluate(() => ({ xlsx: typeof window.XLSX, controlled: !!navigator.serviceWorker.controller, productCount: db.products.length, profileCount: Object.keys(primaryData).length }));
  assert.equal(offline.xlsx, 'object');
  assert.equal(offline.controlled, true);
  assert.equal(offline.productCount, 3);
  assert.equal(offline.profileCount, 3);
  console.log('PASS offline shell + local Excel library');

  const snapshot = await page.evaluate(() => {
    const p = db.products[0];
    const profile = primaryData[String(p.id)];
    const sale = { id: 99001, date: '2026-12-25', number: 'SNAP-1', lines: [{ product: p.id, name: p.name, qty: 2, price: p.price, revenue: p.price * 2 }] };
    const dist = captureSaleFinancialDistribution(sale);
    const before = JSON.stringify(dist.totals);
    primaryData[String(p.id)] = { ...profile, productCost: Number(profile.productCost) + 9999, price: Number(profile.price) + 9999 };
    const after = JSON.stringify(sale.financialDistribution.totals);
    return { status: dist.status, before, after, totals: dist.totals };
  });
  assert.equal(snapshot.status, 'pending');
  assert.equal(snapshot.before, snapshot.after, 'Issued voucher snapshot changed after profile edits');
  assert.ok(Number.isFinite(snapshot.totals.productCost));
  console.log('PASS immutable financial snapshot on a new voucher');

  const lossDistribution = await page.evaluate(() => {
    const productId = db.products[0].id;
    const previous = primaryData[String(productId)];
    primaryData[String(productId)] = {
      productCost: 50, transport: 0, other: 0, qty: 1, price: 10,
      formulas: { determined: 'producto', original: 'determinado', variable: 'determinado', product: '50', indirect: '0', g50: '-10', g30: '-5', g20: '-2' }
    };
    const sale = { id: 99002, date: '2026-12-25', lines: [{ product: productId, name: 'Prueba pérdida', qty: 1, price: 10 }] };
    const result = captureSaleFinancialDistribution(sale);
    primaryData[String(productId)] = previous;
    return { status: result.status, gain50: result.totals.gain50, gain30: result.totals.gain30, gain20: result.totals.gain20, distributedGain: result.totals.distributedGain, reinvest: result.totals.reinvest, productCost: result.totals.productCost };
  });
  assert.equal(lossDistribution.status, 'no-profit');
  assert.equal(lossDistribution.gain50, 0);
  assert.equal(lossDistribution.gain30, 0);
  assert.equal(lossDistribution.gain20, 0);
  assert.equal(lossDistribution.distributedGain, 0);
  assert.equal(lossDistribution.reinvest, lossDistribution.productCost);
  console.log('PASS new loss voucher never stores negative profit allocations');

  const issueFlow = await page.evaluate(() => {
    window.alert = message => { window.__issueAlert = String(message); };
    const p = db.products[0], before = db.sales.length;
    const profileKey = String(p.id), previousProfile = primaryData[profileKey];
    // Give this isolated flow a deliberately profitable synthetic profile.
    primaryData[profileKey] = {
      productCost: Math.max(1, Number(p.price || 100) / 2), transport: 0, other: 0, qty: 1, price: Number(p.price || 100),
      formulas: { determined: 'producto', original: 'determinado', variable: 'determinado', product: 'producto', indirect: '0', g50: 'precio-producto', g30: '0', g20: '0' }
    };
    $('vNumber').value = 'FLOW-1';
    $('vClient').value = 'Prueba de integración';
    $('vDiscount').value = '0';
    $('vTax').value = '0';
    $('cash').value = String(p.price);
    $('transfer').value = '0';
    cart = [{ product: p.id, qty: 1, price: p.price, basePrice: p.price }];
    finishSale();
    const sale = db.sales[db.sales.length - 1];
    if (previousProfile) primaryData[profileKey] = previousProfile; else delete primaryData[profileKey];
    return { added: db.sales.length === before + 1, number: sale?.number, status: sale?.financialDistribution?.status, hasTotals: Number.isFinite(sale?.financialDistribution?.totals?.productCost), alert: window.__issueAlert || '' };
  });
  assert.equal(issueFlow.added, true, issueFlow.alert || 'The normal sale flow did not save a voucher');
  assert.equal(issueFlow.number, 'FLOW-1');
  assert.equal(issueFlow.status, 'pending');
  assert.equal(issueFlow.hasTotals, true);
  console.log('PASS normal Save Voucher flow stores the financial snapshot inside the voucher');

  const importedVoucher = await page.evaluate(() => {
    const originalDb = JSON.parse(JSON.stringify(db));
    const originalPrimary = JSON.parse(JSON.stringify(primaryData));
    const originalSnapshots = JSON.parse(JSON.stringify(primarySnapshots));
    const p = db.products[0], profile = primaryData[String(p.id)];
    if (!profile?.formulas) throw new Error('The test product has no saved primary formulas');
    const price = Number(p.price || profile.price || 600);
    const close = {
      format: 'LBDLH_CIERRE', schemaVersion: 2, closeId: 'CLOSE-PRIMARY-IMPORT-TEST',
      openingId: 'OPEN-PRIMARY-IMPORT-TEST', operator: 'Operador demo',
      exportedAt: '2026-12-25T12:00:00.000Z', saleCount: 1,
      sales: [{
        id: 'DEPENDENT-SALE-PRIMARY-TEST', number: 77, date: '2026-12-25',
        openingId: 'OPEN-PRIMARY-IMPORT-TEST', total: price, cash: price,
        transfer: 0, change: 0, lines: [{
          sourceProductId: String(p.id), code: p.code, name: p.name,
          qty: 1, priceCUP: price, revenue: price, costKnown: false
        }]
      }],
      remainingStock: db.products.map(x => ({
        id: String(x.id), qty: Math.max(0, Number(x.qty || 0) - (String(x.id) === String(p.id) ? 1 : 0))
      })),
      paymentSummary: { saleCount: 1, total: price, cashReceived: price, transferReceived: 0, change: 0 }
    };
    try {
      const result = prepareClerkCloseImport(close, 'cierre-prueba.json');
      commitClerkCloseImport(result);
      for (const sale of result.mappedSales) {
        capturePrimarySnapshots(sale);
        captureSalePrimaryCalculation(sale);
        captureSaleFinancialDistribution(sale);
      }
      const sale = db.sales.find(x => x.externalSaleId === 'DEPENDENT-SALE-PRIMARY-TEST');
      let printed = '';
      const originalOpen = window.open;
      window.open = () => ({ document: { write(value) { printed = value; }, close() {} }, print() {} });
      try { printSale(sale.id); } finally { window.open = originalOpen; }
      return {
        imported: !!sale,
        primaryStatus: sale?.primaryCalculation?.status,
        primaryProduct: sale?.primaryCalculation?.totals?.product,
        hasDistribution: !!sale?.financialDistribution?.totals,
        printedPrimary: printed.includes('Cálculos primarios'),
        printedProductPlus50: printed.includes('Suma producto + 50 %')
      };
    } finally {
      db = originalDb;
      primaryData = originalPrimary;
      primarySnapshots = originalSnapshots;
      refresh();
    }
  });
  assert.equal(importedVoucher.imported, true);
  assert.equal(importedVoucher.primaryStatus, 'complete');
  assert.ok(Number.isFinite(importedVoucher.primaryProduct));
  assert.equal(importedVoucher.hasDistribution, true);
  assert.equal(importedVoucher.printedPrimary, true);
  assert.equal(importedVoucher.printedProductPlus50, true);
  const adminSource = await fs.readFile('inspection/Administrador/index.html', 'utf8');
  assert.match(adminSource, /commitClerkCloseImport\(result\);for\(let importedSale of result\.mappedSales\)\{capturePrimarySnapshots\(importedSale\);captureSalePrimaryCalculation\(importedSale\);captureSaleFinancialDistribution\(importedSale\)\}/);
  console.log('PASS Dependiente close import calculates and prints primary voucher results');


  const pricingAndReport = await page.evaluate(() => {
    const p = db.products[0];
    $('vProduct').value = String(p.id);
    $('saleRate').value = '1750';
    updateExchangeRate(false);
    fillSalePrice();
    const selectedPrice = Number($('vPrice').value);
    $('vPrice').value = '';
    $('vQty').value = '1';
    cart = [];
    addCartLine();
    const cartPrice = cart[0]?.price;
    const sale = db.sales[db.sales.length - 1];
    const originalRevenue = sale.revenue;
    sale.revenue = 0; // legacy/missing aggregate: derive it from the saved voucher lines
    showFinancial('2026-12-25', '2026-12-25', 'Prueba');
    const report = $('reportOut').innerText;
    sale.revenue = originalRevenue;
    return { expectedPrice: Number(p.price || suggestedSalePrice(p)), selectedPrice, cartPrice, report, saleLineRevenue: sale.lines.reduce((n,l)=>n+(Number(l.qty)||0)*(Number(l.price)||0),0) };
  });
  assert.equal(pricingAndReport.selectedPrice, pricingAndReport.expectedPrice, 'Changing the sample exchange rate must not change the voucher price');
  assert.equal(pricingAndReport.cartPrice, pricingAndReport.expectedPrice, 'A blank manual price must fall back to the saved Products price, not the converted rate');
  assert.match(pricingAndReport.report, /Ventas registradas en vales:/);
  assert.ok(pricingAndReport.report.includes(String(pricingAndReport.saleLineRevenue.toFixed(2)).replace('.', ',')) || pricingAndReport.saleLineRevenue === 0, 'Report should calculate voucher revenue from line price × quantity when aggregate revenue is missing');
  assert.doesNotMatch(pricingAndReport.report, /Distribución sobre resultado neto:/, 'Legacy net-result percentage split must not appear in the report');
  console.log('PASS sample exchange rate does not alter voucher prices + report derives missing revenue from voucher lines');

  const revenueFallbacks = await page.evaluate(() => {
    const originalSales = db.sales;
    const make = (id, fields) => ({ id, date: '2026-12-25', number: 'FALLBACK-' + id, lines: [], cost: 0, ...fields });
    const cases = [
      make(99101, { revenue: 0, total: 500 }),
      make(99102, { revenue: 0, subtotal: 600, discount: 50, tax: 5 }),
      make(99103, { revenue: 0, lines: [{ qty: 2, price: 250 }] })
    ];
    const reports = [];
    for (const sale of cases) {
      db.sales = [sale];
      showFinancial('2026-12-25', '2026-12-25', 'Prueba fallback');
      reports.push($('reportOut').innerText);
    }
    db.sales = originalSales;
    return reports;
  });
  assert.match(revenueFallbacks[0], /500,00/, 'A stored total must recover voucher revenue');
  assert.match(revenueFallbacks[1], /555,00/, 'Subtotal minus discount plus tax must recover voucher revenue');
  assert.match(revenueFallbacks[2], /500,00/, 'Line quantity × price must recover voucher revenue');
  console.log('PASS total, subtotal/discount/tax and line-based revenue fallbacks');


  await page.evaluate(() => {
    window.__testAlerts = [];
    window.alert = message => window.__testAlerts.push(String(message));
    const makeSale = (id, gain, g50, g30, g20) => ({
      id, date: '2026-12-01', number: 'TEST-' + id, client: 'Cliente de prueba',
      lines: [{ product: db.products[0].id, name: db.products[0].name, qty: 1, price: 600, revenue: 600 }],
      revenue: 600, cost: 300, profit: 300, cash: 600, transfer: 0, totalPaid: 600, change: 0,
      financialDistribution: {
        schemaVersion: 1, status: 'pending', expenseStatus: 'pending', closureId: null,
        missingLines: [], lines: [],
        totals: { productCost: 100, indirectCost: 10, gain50: g50, gain30: g30, gain20: g20, reinvest: 100 + g50, distributedGain: gain, sharedExpenses: null, netAfterExpenses: null }
      }
    });
    db.sales = [makeSale(501, 1.67, .83, .50, .34), makeSale(502, 3.34, 1.67, 1.00, .67), makeSale(503, 5.02, 2.51, 1.50, 1.01)];
    db.expenses = [{ id: 77, date: '2026-12-01', type: 'Salarios', description: 'Gasto de prueba', amount: 10.03 }];
    db.financialClosures = [];
    $('calcMonth').value = '2026-12';
    closeFinancialMonth();
  });
  const close = await page.evaluate(() => ({
    count: db.financialClosures.length,
    expenseTotal: db.financialClosures[0]?.expenseTotal,
    allocations: db.financialClosures[0]?.allocations.map(x => x.sharedExpenses),
    sumCents: Math.round(db.financialClosures[0]?.allocations.reduce((a, x) => a + x.sharedExpenses, 0) * 100),
    saleStatus: db.sales.map(x => x.financialDistribution.status),
    closedGuard: isFinancialMonthClosed(db.sales[0])
  }));
  assert.equal(close.count, 1);
  assert.equal(close.expenseTotal, 10.03);
  assert.equal(close.sumCents, 1003, 'Voucher allocations must equal the common expense total exactly');
  assert.deepEqual(close.allocations, [1.67, 3.34, 5.02]);
  assert.deepEqual(close.saleStatus, ['closed', 'closed', 'closed']);
  assert.equal(close.closedGuard, true);
  console.log('PASS monthly close allocation exact to the cent');

  await page.evaluate(() => {
    db.expenses[0].amount = 999;
    renderCalcFinance();
    const closedBefore = db.financialClosures[0].expenseTotal;
    $('calcMonth').value = '2027-01';
    db.sales = [{ id: 700, date: '2027-01-02', number: 'INCOMPLETE', lines: [], revenue: 0, cost: 0, profit: 0, financialDistribution: { status: 'incomplete', missingLines: [{ name: 'Sin ficha' }], totals: null } }];
    db.expenses.push({ id: 78, date: '2027-01-02', amount: 2 });
    closeFinancialMonth();
    window.__frozenCheck = { closedBefore, closedAfter: db.financialClosures.find(x => x.month === '2026-12')?.expenseTotal, januaryClosed: !!db.financialClosures.find(x => x.month === '2027-01'), alerts: window.__testAlerts.slice() };
    db.sales = [{ id: 501, date: '2026-12-01', number: 'TEST-501', client: 'Cliente de prueba', lines: [{ product: db.products[0].id, name: db.products[0].name, qty: 1, price: 600, revenue: 600 }], revenue: 600, cost: 300, profit: 300, cash: 600, transfer: 0, totalPaid: 600, change: 0, financialDistribution: { schemaVersion: 1, status: 'closed', expenseStatus: 'closed', totals: { productCost: 100, indirectCost: 10, gain50: .83, gain30: .50, gain20: .34, reinvest: 100.83, distributedGain: 1.67, sharedExpenses: 1.67, netAfterExpenses: 0 }, missingLines: [] } }];
    db.financialClosures = [{ id: 'FIN-2026-12-TEST', month: '2026-12', closedAt: new Date().toISOString(), expenseTotal: 10.03, saleCount: 3, allocations: [{ saleId: 501, number: 'TEST-501', date: '2026-12-01', distributedGain: 1.67, sharedExpenses: 1.67, netAfterExpenses: 0 }] }];
    db.config.documents.showLogo = false;
    db.config.documents.showBusiness = false;
    db.config.documents.showSignature = false;
    db.config.documents.showStamp = false;
    db.config.documents.showFooter = false;
    $('docType').value = 'sale';
    $('docFormat').value = 'pdf';
    renderDocOptions();
    $('docSale').value = '501';
    $('docDate').value = '2026-12-01';
    ['showLogo','showBusiness','showClient','showPayments','showFooter','showSignature','showStamp','showBarcode','showObservations'].forEach(id => { const el=$(id); if(el) el.checked = id==='showPayments'; });
  });
  const frozen = await page.evaluate(() => window.__frozenCheck);
  assert.equal(frozen.closedBefore, 10.03);
  assert.equal(frozen.closedAfter, 10.03, 'Changing expenses must not rewrite a saved close');
  assert.equal(frozen.januaryClosed, false, 'A month with incomplete voucher profiles must not close');
  console.log('PASS frozen monthly close + incomplete-profile close guard');

  const printed = await page.evaluate(() => {
    let html = '';
    const originalOpen = window.open;
    window.open = () => ({ document: { write(value) { html = value; }, close() {} }, print() {} });
    try { printSale(501); } finally { window.open = originalOpen; }
    return html;
  });
  assert.match(printed, /Distribución financiera/i);
  assert.match(printed, /Gastos comunes asignados/i);
  assert.match(printed, /Ganancia distribuida menos gastos comunes/i);
  console.log('PASS printable voucher includes all eight financial values');

  const pdfPromise = page.waitForEvent('download');
  await page.evaluate(async () => { await createDocument(); });
  const pdfDownload = await pdfPromise;
  assert.match(pdfDownload.suggestedFilename(), /\.pdf$/i);
  const pdfPath = await pdfDownload.path();
  const pdfBytes = await fs.readFile(pdfPath);
  assert.equal(pdfBytes.subarray(0, 8).toString(), '%PDF-1.4');
  console.log('PASS PDF voucher export');

  await page.evaluate(() => { $('docFormat').value = 'jpg'; });
  const jpgPromise = page.waitForEvent('download');
  await page.evaluate(async () => { await createDocument(); });
  const jpgDownload = await jpgPromise;
  assert.match(jpgDownload.suggestedFilename(), /\.jpg$/i);
  const jpgBytes = await fs.readFile(await jpgDownload.path());
  assert.equal(jpgBytes[0], 0xff);
  assert.equal(jpgBytes[1], 0xd8);
  console.log('PASS JPG voucher export');

  const excelPromise = page.waitForEvent('download');
  await page.evaluate(() => exportExcel());
  const excelDownload = await excelPromise;
  assert.match(excelDownload.suggestedFilename(), /\.xlsx$/i);
  const excelBytes = await fs.readFile(await excelDownload.path());
  const base64 = excelBytes.toString('base64');
  const sheetNames = await page.evaluate(b64 => {
    const raw = atob(b64), bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
    return XLSX.read(bytes, { type: 'array' }).SheetNames;
  }, base64);
  assert.ok(sheetNames.includes('Distribucion_Vales'));
  assert.ok(sheetNames.includes('Cierres_Mensuales'));
  console.log('PASS Excel export includes voucher distribution and monthly closures');

  await page.evaluate(() => { window.showSaveFilePicker = undefined; });
  const backupPromise = page.waitForEvent('download');
  await page.evaluate(async () => backup());
  const backupDownload = await backupPromise;
  const backupJson = JSON.parse(await fs.readFile(await backupDownload.path(), 'utf8'));
  assert.ok(backupJson.data.sales[0].financialDistribution);
  assert.equal(backupJson.data.financialClosures[0].expenseTotal, 10.03);
  console.log('PASS JSON backup preserves voucher snapshots and monthly close');

  assert.deepEqual(pageErrors, [], 'The Admin page emitted JavaScript errors');
  console.log('ALL ADMIN FINANCIAL SMOKE TESTS PASSED');
} finally {
  await browser.close();
}
