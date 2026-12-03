/* Run: node tests/parser.test.js  — checks the payment-message reader against real message formats. */
const fs = require('fs'), path = require('path');
const src = fs.readFileSync(path.join(__dirname, '..', 'docs', 'index.html'), 'utf8');
const code = src.slice(src.indexOf('/* PARSER-START'), src.indexOf('/* PARSER-END */'));
const MZP = new Function(code + '; return MZP;')();
const NOW = new Date(2026, 11, 3, 12, 0);
const cases = [
  ['Your credit card ending with#5019 was charged for EGP 2964.00 at WE-FBB-Pre on 03/09/25 at 06:25. Card available limit is EGP 15855.86. For more details, please visit https://cib.eg/mb', { kind: 'e', amount: 2964, cur: 'EGP', who: 'WE-FBB-Pre' }],
  ['Your credit card ending with#5019 was charged for EGP 1500.00 at WE-Mobile-Post on 03/09/25 at 06:26. Card available limit is EGP 11391.86.', { kind: 'e', amount: 1500, cur: 'EGP', who: 'WE-Mobile-Post' }],
  ['You received EGP 1,500.00 via InstaPay from AHMED M. Ref 8841203.', { kind: 'i', amount: 1500, cur: 'EGP' }],
  ['تم خصم 10000.00EGP من بطاقة الخصم المباشر رقم 5409 عند NBE ATM373 يوم 26/06 الساعه 21:16 المتاح للمزيد إتصل ب 19623', null],
  ['عميلنا العزيز، تم تسجيل شكواكم برقم 11664754445-1 للاطلاع على آلية التعامل مع الشكاوى، برجاء الدخول على الرابط التالي https://www.nbe.com.eg/x.pdf', null],
  ['Dear Customer, Your Credit Card XXXX outstanding amount for June 2025 is QAR 1204.74. Please settle the total amount before 1:00 PM today. If not settled, QIB will process the amount as a commodity Murabaha.', null],
  ['Dear Customer, QIB has purchased 1204.74 units of Platinum and sold it to you for QAR 1216.79 as per agreed tenure and profit mentioned in the terms of your Credit Card. In case of objection please call 44020050', null],
  ['ABC BANK: Rs 5,000.00 credited to A/c XX1234 on 08/03/2023.\nAvl Bal: Rs 18,240.55.', { kind: 'i', amount: 5000, cur: 'INR' }],
  ['Rs 450.00 debited from A/c XX1234 on 26-08-26 to VPA swiggy@bank\n(UPI Ref No 4182XXXXXXXX).\nAvl Bal Rs 18,240.55', { kind: 'e', amount: 450, cur: 'INR', who: 'swiggy@bank' }],
  ['Money credited to your Venmo balance. Transfer to your bank overnight.', null],
  ['[Name] paid $[amount] to your Venmo balance [description of transaction]. Leave it in Venmo or transfer it to your bank account.', null],
  ["You've received $750.00\nGood news!\nJohn M. sent you $750.00.\nThe money is pending in your account.", { kind: 'i', amount: 750, cur: 'USD' }],
  ['You have received Tk 500.00 from 01712345678.\nTrxID: BIK7A8G9XZ.\nFee: Tk 5.00.\nBalance: Tk 12,450.33.', { kind: 'i', amount: 500, cur: 'BDT', who: '' }],
  ['Payment received for order #45821.\nTotal charged: $84.50.', null],
  ['HDFC Bank: A/c *4920 CREDITED with INR 76,400.00 on 30-Jun-25 by NEFT - NEXA TECH SALARY.\nAvl Bal: INR 78,150.00.', { kind: 'i', amount: 76400, cur: 'INR', salary: true }],
  ['Emirates NBD: AED 5,000.00 credited to your account XX1234 on 03-Dec-2026.\nAvl Bal: AED 18,250.75.', { kind: 'i', amount: 5000, cur: 'AED', date: '2026-12-03' }],
  ['Emirates NBD: Salary of AED 12,000.00 credited to A/c XX1234.\nAvl Bal: AED 25,300.00.', { kind: 'i', amount: 12000, cur: 'AED', salary: true }],
  ['Mashreq: Salary AED 15,000.00 credited to your account XX5678 on 03-Dec-2026.\nAvailable balance: AED 32,100.00.', { kind: 'i', amount: 15000, cur: 'AED', salary: true, date: '2026-12-03' }],
  ['Mashreq: AED 750.00 credited to your account XX5678 from ABC Trading LLC.\nRef: FT123456789. Avl Bal: AED 32,850.00.', { kind: 'i', amount: 750, cur: 'AED', who: 'ABC Trading LLC' }],
  ['ADCB: Your salary of AED 18,500.00 has been credited to account XX9012.\nAvl Bal: AED 21,400.00.', { kind: 'i', amount: 18500, cur: 'AED', salary: true }],
  ['QNB: QAR 8,500.00 credited to your account XX4321 on 03-Dec-2026.\nAvailable balance: QAR 14,780.00.', { kind: 'i', amount: 8500, cur: 'QAR' }],
  ['QNB: Salary QAR 20,000.00 credited to account XX4321.\nAvailable balance: QAR 26,280.00.', { kind: 'i', amount: 20000, cur: 'QAR', salary: true }],
  ['sarie: SAR 450.00 credited to SA03...2233.\nAvail bal: SAR 12,450.00.', { kind: 'i', amount: 450, cur: 'SAR' }],
  ['Al Rajhi Bank: Immediate Funds Transfer 500.00 MYR To Interbank Giro (IBG) – Accepted 04/10/2016 06:13:56.', { kind: 'e', amount: 500, cur: 'MYR' }],
  ['Al Rajhi Bank: SAR 3,500.00 credited to your account XX7890.\nAvail bal: SAR 9,250.00.', { kind: 'i', amount: 3500, cur: 'SAR' }],
  ['بنك الإمارات دبي الوطني: تم إيداع مبلغ 5,000.00 درهم في حسابك XX1234 بتاريخ 03-12-2026.\nالرصيد المتاح: 18,250.75 درهم.', { kind: 'i', amount: 5000, cur: 'AED', date: '2026-12-03' }],
  ['sarie: تم إيداع مبلغ 450.00 ريال في حساب SA03...2233.\nالرصيد المتاح: 12,450.00 ريال.', { kind: 'i', amount: 450, cur: 'SAR' }],
  ['InstaPay: EGP 200.00 sent to SARA.', { kind: 'e', amount: 200, cur: 'EGP', who: 'SARA' }],
  ['InstaPay: You received EGP 1,200.00 from Ahmed.', { kind: 'i', amount: 1200, cur: 'EGP', who: 'Ahmed' }],
  ['Your account was credited by EGP 100.', { kind: 'i', amount: 100, cur: 'EGP' }],
  ['NBE: Your account XX1234 has been credited with EGP 1,250.00\nvia InstaPay from Ahmed Mohamed.\nRef: 202603031234567890.\nAvl Bal: EGP 8,450.00.', { kind: 'i', amount: 1250, cur: 'EGP', who: 'Ahmed Mohamed' }],
  ['InstaPay\nAmount: EGP 1,250.00\nSender: 01XXXXXXXXX\nReference: 123456789012', { kind: 'i', amount: 1250, cur: 'EGP', who: '' }],
  /* things that must be ignored */
  ['Your OTP for the transaction of EGP 500.00 is 482913. Do not share it.', null],
  ['Enjoy 20% cashback offer on purchases above EGP 1000 with your CIB card!', null],
  ['Your transaction of EGP 300.00 at Carrefour was declined.', null],
  ['تم شراء بمبلغ 350.50 جنيه من كارفور باستخدام بطاقتك 1234', { kind: 'e', amount: 350.5, cur: 'EGP' }]
];
let fail = 0;
cases.forEach(([msg, exp], i) => {
  const r = MZP.parse(msg, NOW);
  let ok;
  if (exp === null) ok = r === null;
  else ok = r && Object.keys(exp).every(k => r[k] === exp[k]);
  if (!ok) { fail++; console.log('FAIL #' + (i + 1), JSON.stringify(msg.slice(0, 70)), '\n   got', JSON.stringify(r), '\n   want', JSON.stringify(exp)); }
});
console.log((cases.length - fail) + '/' + cases.length + ' passed');
process.exit(fail ? 1 : 0);
