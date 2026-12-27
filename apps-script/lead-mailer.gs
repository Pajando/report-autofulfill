/**
 * AO Audit leads -> Alejandro's inbox -> report robot.
 * Lives inside the "AO Audit leads" Google Form (Apps Script). Run setup() once.
 * A lead is always saved in the form and its Sheet first, so nothing is lost if this fails.
 */
function setup() {
  const form = FormApp.getActiveForm();
  const on = ScriptApp.getProjectTriggers().some(t => t.getHandlerFunction() === 'onLead');
  if (!on) ScriptApp.newTrigger('onLead').forForm(form).onFormSubmit().create();
  console.log('AO Audit lead emails are on.');
}

function onLead(e) {
  const a = {};
  e.response.getItemResponses().forEach(r => { a[r.getItem().getTitle()] = String(r.getResponse() || ''); });
  const oneLine = (s, n) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, n);
  const site = oneLine(a.Website, 200).replace(/^https?:\/\//, '').replace(/\/.*$/, '');
  const business = oneLine(a.Business, 80) || site || 'unknown business';
  const scored = /^\d{1,3}$/.test(a.Score);

  MailApp.sendEmail({
    to: Session.getEffectiveUser().getEmail(),
    name: 'AO Audit lead',
    subject: `AO Audit lead — ${business} ${scored ? 'scored ' + a.Score : "couldn't be scanned, run it manually"} [AOLEAD]`,
    body: [
      `Name: ${oneLine(a.Name, 80) || '(not given)'}`,
      `Email: ${oneLine(a.Email, 200)}`,
      `Business: ${business}`,
      `Website: ${site}`,
      `Score: ${scored ? a.Score : 'not scored'}`,
      '',
      scored ? 'The robot emails them the full report. You get a copy when it goes out.'
             : "NEXT STEP: our scanner couldn't open their site. Run the scan by hand, then email them what you find.",
      '',
      'For the robot (leave this here):',
      'report_json',
      a['Report JSON'] || '',
    ].join('\n'),
  });

  // Fixed wording on purpose: nothing a visitor typed is sent out from this account except a plain web address.
  const email = oneLine(a.Email, 200);
  if (!/^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+$/.test(email) || /@(example\.(com|org)|test\.com)$/i.test(email)) return;
  const safeSite = /^[a-z0-9.-]{3,100}$/i.test(site) ? site : 'your website';
  MailApp.sendEmail({
    to: email,
    name: 'Alejandro Ojeda, AO Audit',
    subject: scored ? 'Your AO Report is on its way' : 'We got your request',
    body: (scored
      ? `Hi,\n\nThanks for scanning ${safeSite}. Your AO Score is ${a.Score} out of 100.\n\nYour full report, with every finding explained and what to fix first, will be in this inbox within 48 hours.`
      : `Hi,\n\nThanks for asking us to check ${safeSite}.\n\nOur scanner couldn't open your site this time. That doesn't mean AI can't read it, so we didn't give you a score. We'll open your site by hand and email you what we find.`)
      + '\n\nQuestions? Just reply.\n\nAlejandro\naoaudit.com',
  });
}
