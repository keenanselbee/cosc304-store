// Match the browser's monotonic, account-bound state and document visit lifetime.
function acceptClientState(client, next, at) {
  if (!next || client.expired) return false;
  if (client.state && (next.me?.id !== client.state.me.id || next.event_id !== client.state.event_id)) {
    throw Error('Diagnostic account or event identity changed');
  }
  if (client.state && (next.generation < client.state.generation ||
      next.generation === client.state.generation && next.revision < client.state.revision)) return false;
  for (const reset of client.resetResponses || []) {
    if (reset.recovered_ms === undefined && next.generation > reset.generation) {
      reset.recovered_ms = at;
      reset.recovery_ms = at - reset.at_ms;
      reset.next_generation = next.generation;
    }
  }
  if (next.event_id === client.visit?.event_id && next.completed_finale &&
      next.completed_finale.cue_id !== client.visit.finale_id) {
    client.expired = true;
    client.expiredAt = at;
    client.exitReason = 'completed-finale-state';
    return false;
  }
  client.state = next;
  client.receivedAt = at;
  return true;
}

function expireClientVisit(client, at) {
  if (client.expired) return true;
  const result = client.state?.round?.result || client.state?.result;
  // auction-finale.js navigates at its server-clock deadline, without waiting
  // for the following reset poll. Reproduce that document lifetime in HTTP clients.
  if (result?.item?.slug === 'astral-prism' && result.outcome === 'sold' &&
      Number.isFinite(result.finale_ends_at) && Number.isFinite(client.receivedAt) &&
      client.state.server_time + at - client.receivedAt >= result.finale_ends_at) {
    client.expired = true;
    client.expiredAt = at;
    client.exitReason = 'sold-prism-clock';
  }
  return Boolean(client.expired);
}

async function periodicClient({client, period, end, now, sleep, invoke, delay = 0}) {
  await client.admission;
  if (!client.state) return;
  await sleep(delay);
  // Recheck after sleeping: a state poll can end this visit during the wait.
  while (now() < end && !client.expired) {
    await invoke();
    await sleep(Math.min(period, Math.max(0, end - now())));
  }
}
function notePresenceState(client, accepted, at, measuring) {
  if (!accepted) return;
  client.pollFailed = false;
  // Preparing an HTTP account is not a state read by the fresh browser document.
  if (measuring) client.lastPresenceStateAt = at;
}
module.exports = {acceptClientState, expireClientVisit, periodicClient, notePresenceState};
