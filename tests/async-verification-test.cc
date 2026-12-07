#include "async-verification.h"
#include "gated-a3.h"
#include "ns3/boolean.h"
#include "ns3/simulator.h"

#include <stdexcept>
#include <string>
#include <vector>

using namespace ns3;
using namespace secureai;

namespace
{
void Check(bool condition, const char* message)
{
    if (!condition)
        throw std::runtime_error(message);
}

class Rrc final : public NrHandoverManagementSapUser
{
  public:
    std::vector<uint8_t> AddUeMeasReportConfigForHandover(NrRrcSap::ReportConfigEutra config) override
    {
        Check(config.reportOnLeave, "A3 leave reports must be enabled");
        return {1};
    }
    void TriggerHandover(uint16_t rnti, uint16_t cell) override
    {
        Check(rnti == 4 && cell == 2, "Wrong RRC context");
        ++starts;
    }
    unsigned starts{};
};

void Run(const std::string& scenario)
{
    auto root = GenerateSecret();
    Endpoint ue(root, {1, 1, 2}, Role::Ue);
    Endpoint target(root, {1, 1, 2}, Role::Target);
    Rrc rrc;
    auto gate = CreateObject<GatedA3>();
    gate->SetAttribute("ObserveCandidateChanges", BooleanValue(true));
    gate->SetNrHandoverManagementSapUser(&rrc);
    gate->Initialize();
    bool connected = true;
    std::vector<std::pair<uint32_t, Envelope>> requests;
    std::vector<std::pair<uint32_t, std::string>> decisions;
    const auto validity = MilliSeconds(scenario == "renew-expired" ? 10 : 100);
    AsyncVerification exchange(&ue, &target, 2, validity,
        [&](uint16_t rnti) { return connected && rnti == 4; },
        [&](uint32_t id, const Envelope& request) {
            requests.emplace_back(id, request);
            return true;
        },
        [&](const AsyncVerification::Transaction& tx, bool valid, const char* reason) {
            decisions.emplace_back(tx.id, reason);
            if (valid)
                gate->StartVerifiedHandover(tx.rnti, tx.target);
        });
    gate->requestVerification = [&](uint16_t rnti, uint16_t cell) { exchange.Nominate(rnti, cell); };
    gate->withdraw = [&](uint16_t rnti) { exchange.Withdraw(rnti); };
    auto report = [&](uint16_t cell, uint8_t measId = 1) {
        NrRrcSap::MeasResults results{};
        results.measId = measId;
        if (cell)
        {
            results.haveMeasResultNeighCells = true;
            NrRrcSap::MeasResultEutra neighbour{};
            neighbour.physCellId = cell;
            neighbour.haveRsrpResult = true;
            neighbour.rsrpResult = 70;
            results.measResultListEutra.push_back(neighbour);
            if (scenario == "two-neighbours")
            {
                neighbour.physCellId = cell == 2 ? 3 : 2;
                neighbour.rsrpResult = 65;
                results.measResultListEutra.push_back(neighbour);
            }
        }
        gate->GetNrHandoverManagementSapProvider()->ReportUeMeas(4, results);
    };
    std::optional<Envelope> response;
    auto obtainReply = [&] {
        const auto& [id, request] = requests.back();
        exchange.Request(id, request, 4, [&](uint32_t, const Envelope& reply) {
            response = reply;
            return true;
        });
        Check(response.has_value(), "Target must produce protected confirmation");
    };
    auto confirm = [&] { exchange.Confirmation(1, response.value()); };
    // FIFO ordering at one ns-3 timestamp depends on insertion order.
    if (scenario == "confirmation-first")
        Simulator::Schedule(MilliSeconds(100), confirm);
    report(2);
    Check(requests.size() == 1 && requests.front().first == 1, "Missing first request");
    obtainReply();
    using Decisions = decltype(decisions);
    Decisions expected;
    unsigned expectedStarts = 0;
    if (scenario == "confirmation-first" || scenario == "timeout-first")
    {
        if (scenario == "timeout-first")
            Simulator::Schedule(MilliSeconds(100), confirm);
        expected = {{1, "network_timeout"}};
    }
    else if (scenario == "duplicate")
    {
        report(2);
        report(0, 99); // An unrelated report cannot withdraw an A3 candidate.
        Check(requests.size() == 1, "Duplicate nomination sent a second request");
        auto corrupted = response.value();
        corrupted.tag[0] ^= 1;
        exchange.Confirmation(1, corrupted);
        Check(decisions.empty(), "Bad tag admitted or consumed transaction");
        exchange.Request(1, requests.front().second, 4, [](uint32_t, const Envelope&) -> bool {
            throw std::runtime_error("Repeated request produced a second confirmation");
        });
        confirm();
        confirm();
        expected = {{1, "mutually_verified"}};
        expectedStarts = 1;
    }
    else if (scenario == "two-neighbours")
    {
        report(2);
        Check(requests.size() == 1, "Duplicate dual report opened another transaction");
        report(3);
        confirm();
        report(2);
        obtainReply();
        report(0);
        exchange.Confirmation(3, *response);
        expected = {{1, "candidate_superseded"}, {2, "unprovisioned"}, {3, "candidate_withdrawn"}};
    }
    else if (scenario == "superseded")
    {
        report(3); // An unprovisioned target still supersedes the old nomination.
        report(2);
        Check(requests.size() == 2 && requests.back().first == 3, "No fresh transaction");
        confirm();
        exchange.Confirmation(3, *response); // Correct trace ID alone cannot authorize.
        Check(rrc.starts == 0 && decisions.size() == 2, "Old confirmation admitted");
        obtainReply();
        exchange.Confirmation(3, *response);
        expected = {{1, "candidate_superseded"}, {2, "unprovisioned"}, {3, "mutually_verified"}};
        expectedStarts = 1;
    }
    else if (scenario == "withdrawn")
    {
        report(0);
        confirm();
        expected = {{1, "candidate_withdrawn"}};
    }
    else if (scenario == "renew-expired")
    {
        Simulator::Schedule(MilliSeconds(11), [&] {
            report(2);
            confirm();
            Check(rrc.starts == 0 && requests.size() == 2, "Expired nomination reused");
            obtainReply();
        });
        Simulator::Schedule(MilliSeconds(21), [&] { exchange.Confirmation(2, *response); });
        expected = {{1, "candidate_stale"}, {2, "mutually_verified"}};
        expectedStarts = 1;
    }
    else if (scenario == "connection-loss")
    {
        connected = false;
        exchange.ConnectionLost();
        connected = true; // Same RNTI becomes usable again before the old response arrives.
        confirm();
        expected = {{1, "serving_context_lost"}};
    }
    else
        throw std::runtime_error("Unknown fixture");
    Simulator::Run();
    Check(decisions == expected, "Terminal transaction IDs or reasons differ");
    Check(rrc.starts == expectedStarts, "Unexpected number of RRC SAP calls");
    gate->Dispose();
    Simulator::Destroy();
}
}

int main(int argc, char** argv)
{
    Check(argc == 2, "Expected a fixture name");
    Run(argv[1]);
}
