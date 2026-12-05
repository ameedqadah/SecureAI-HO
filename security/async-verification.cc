#include "async-verification.h"
#include "ns3/simulator.h"

#include <chrono>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <utility>

namespace secureai
{
using ns3::MilliSeconds;
using ns3::Simulator;
namespace
{
constexpr int DeadlineMs = 100;
uint64_t RequestContext(uint32_t id, uint16_t rnti)
{
    return (static_cast<uint64_t>(id) << 16) | rnti;
}

template<class Operation>
auto Timed(double& microseconds, Operation operation)
{
    const auto start = std::chrono::steady_clock::now();
    auto result = operation();
    microseconds += std::chrono::duration<double, std::micro>(
        std::chrono::steady_clock::now() - start).count();
    return result;
}

void Trace(uint32_t id, const char* event, double cryptoUs = 0)
{
    std::cout << "auth_exchange transaction_id=" << id << " event=" << event
              << " time_ns=" << Simulator::Now().GetNanoSeconds()
              << " crypto_host_us=" << cryptoUs << '\n';
}
}

AsyncVerification::AsyncVerification(Endpoint* ue, Endpoint* target, uint16_t provisionedCell,
                                     ns3::Time validity, std::function<bool(uint16_t)> connected,
                                     Send sendRequest, Decision decide)
    : m_ue(ue), m_target(target), m_cell(provisionedCell), m_validity(validity),
      m_connected(std::move(connected)), m_send(std::move(sendRequest)), m_decide(std::move(decide))
{
}

AsyncVerification::~AsyncVerification()
{
    if (m_pending)
        m_timeout.Cancel();
}

void AsyncVerification::Finish(uint32_t id, bool verified, const char* reason)
{
    if (!m_pending || m_pending->id != id)
        return;
    const auto transaction = *m_pending;
    m_pending.reset();
    m_timeout.Cancel();
    m_decide(transaction, verified, reason);
}

void AsyncVerification::Nominate(uint16_t rnti, uint16_t target)
{
    const auto now = Simulator::Now();
    if (m_pending && now - m_pending->started >= MilliSeconds(DeadlineMs))
        Finish(m_pending->id, false, "network_timeout");
    if (m_pending && now - m_pending->started > m_validity)
        Finish(m_pending->id, false, "candidate_stale");
    if (m_pending)
    {
        if (m_pending->rnti == rnti && m_pending->target == target)
        {
            Trace(m_pending->id, "duplicate_nomination");
            return;
        }
        Finish(m_pending->id, false, "candidate_superseded");
    }
    if (m_lastId == std::numeric_limits<uint32_t>::max())
        throw std::overflow_error("Transaction ID exhausted");
    const auto id = ++m_lastId;
    m_pending = Transaction{id, rnti, target, now};
    std::cout << "candidate_nomination transaction_id=" << id << " rnti=" << rnti
              << " target_cell_id=" << target << " time_ns=" << now.GetNanoSeconds() << '\n';
    if (!m_connected(rnti))
        return Finish(id, false, "serving_context_lost");
    if (!m_ue || !m_target || target != m_cell)
        return Finish(id, false, "unprovisioned");
    const auto request = Timed(m_pending->cryptoUs, [&] {
        return m_ue->Seal(now.GetMilliSeconds(), RequestContext(id, rnti));
    });
    m_pending->sequence = request.sequence;
    Trace(id, "request_tx", m_pending->cryptoUs);
    m_timeout = Simulator::Schedule(MilliSeconds(DeadlineMs), [this, id] {
        Finish(id, false, "network_timeout");
    });
    if (!m_send(id, request))
        Finish(id, false, "network_send_failed");
}

void AsyncVerification::Withdraw(uint16_t rnti)
{
    if (m_pending && m_pending->rnti == rnti)
        Finish(m_pending->id, false, "candidate_withdrawn");
}

void AsyncVerification::ConnectionLost()
{
    if (m_pending)
        Finish(m_pending->id, false, "serving_context_lost");
}

void AsyncVerification::Request(uint32_t id, const Envelope& request, uint16_t currentRnti,
                                const Send& reply)
{
    if (!m_target)
        return;
    const auto now = Simulator::Now().GetMilliSeconds();
    double us = 0;
    const auto verdict = Timed(us, [&] {
        return m_target->Verify(request, now, RequestContext(id, currentRnti));
    });
    const bool accepted = verdict == Verdict::Accepted;
    Trace(id, accepted ? "target_verified" : "target_rejected", us);
    if (accepted)
    {
        double sealUs = 0;
        const auto response = Timed(sealUs, [&] { return m_target->Seal(now, request.sequence); });
        Trace(id, reply(id, response) ? "confirmation_tx" : "confirmation_send_failed", sealUs);
        us += sealUs;
    }
    if (m_pending && m_pending->id == id)
        m_pending->cryptoUs += us;
}

void AsyncVerification::Confirmation(uint32_t id, const Envelope& reply)
{
    Trace(id, "confirmation_rx");
    if (!m_pending || m_pending->id != id)
    {
        Trace(id, "obsolete_confirmation");
        return;
    }
    const auto age = Simulator::Now() - m_pending->started;
    if (age >= MilliSeconds(DeadlineMs))
        return Finish(id, false, "network_timeout");
    if (!m_connected(m_pending->rnti))
        return Finish(id, false, "serving_context_lost");
    if (age > m_validity)
        return Finish(id, false, "candidate_stale");
    double us = 0;
    const auto verdict = Timed(us, [&] {
        return m_ue->Verify(reply, Simulator::Now().GetMilliSeconds(), m_pending->sequence);
    });
    m_pending->cryptoUs += us;
    Trace(id, verdict == Verdict::Accepted ? "source_verified" : "invalid_confirmation", us);
    if (verdict == Verdict::Accepted)
        Finish(id, true, "mutually_verified");
}
}
