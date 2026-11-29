#include "handover-security.h"

#include "ns3/core-module.h"
#include "ns3/internet-module.h"
#include "ns3/network-module.h"
#include "ns3/point-to-point-module.h"

#include <openssl/crypto.h>

#include <algorithm>
#include <iostream>
#include <optional>
#include <string>

using namespace ns3;
using secureai::Endpoint;
using secureai::Envelope;
using secureai::Verdict;

namespace
{

using WireEnvelope = std::array<uint8_t, 40>;

void
WriteInteger(WireEnvelope& bytes, size_t offset, uint64_t value)
{
    for (size_t i = offset + 8; i > offset; --i)
    {
        bytes[i - 1] = static_cast<uint8_t>(value);
        value >>= 8;
    }
}

uint64_t
ReadInteger(const WireEnvelope& bytes, size_t offset)
{
    uint64_t value = 0;
    for (size_t i = offset; i < offset + 8; ++i)
    {
        value = (value << 8) | bytes[i];
    }
    return value;
}

void
Send(Ptr<Socket> socket, const Envelope& message)
{
    WireEnvelope wire{};
    WriteInteger(wire, 0, message.sequence);
    WriteInteger(wire, 8, message.issuedMs);
    std::copy(message.ciphertext.begin(), message.ciphertext.end(), wire.begin() + 16);
    std::copy(message.tag.begin(), message.tag.end(), wire.begin() + 24);
    NS_ABORT_MSG_UNLESS(
        socket->Send(Create<Packet>(wire.data(), wire.size())) == static_cast<int>(wire.size()),
        "UDP could not send the full security envelope");
}

std::optional<Envelope>
Receive(Ptr<Socket> socket)
{
    auto packet = socket->Recv();
    WireEnvelope wire{};
    if (!packet || packet->GetSize() != wire.size())
    {
        return std::nullopt;
    }
    packet->CopyData(wire.data(), wire.size());
    Envelope message{ReadInteger(wire, 0), ReadInteger(wire, 8), {}, {}};
    std::copy_n(wire.begin() + 16, message.ciphertext.size(), message.ciphertext.begin());
    std::copy_n(wire.begin() + 24, message.tag.size(), message.tag.begin());
    return message;
}

} // namespace

int
main(int argc, char** argv)
{
    uint32_t oneWayMs = 10;
    uint32_t deadlineMs = 100;
    std::string expectedOutcome;
    std::string expectedTarget;
    CommandLine command(__FILE__);
    command.AddValue("oneWayMs", "Point-to-point propagation time per direction", oneWayMs);
    command.AddValue("deadlineMs", "UE completion deadline from transmit time", deadlineMs);
    command.AddValue("expect", "Optional expected UE outcome for regression tests", expectedOutcome);
    command.AddValue("expectTarget", "Optional expected target outcome for regression tests",
                     expectedTarget);
    command.Parse(argc, argv);
    if (oneWayMs > 200 || deadlineMs == 0 || deadlineMs > 500)
    {
        std::cerr << "Use oneWayMs from 0 to 200 and deadlineMs from 1 to 500.\n";
        return 2;
    }

    NodeContainer nodes;
    nodes.Create(2);
    PointToPointHelper link;
    link.SetDeviceAttribute("DataRate", StringValue("10Mbps"));
    link.SetChannelAttribute("Delay", TimeValue(MilliSeconds(oneWayMs)));
    auto devices = link.Install(nodes);
    InternetStackHelper internet;
    internet.Install(nodes);
    Ipv4AddressHelper ipv4;
    ipv4.SetBase("10.1.0.0", "255.255.255.0");
    auto addresses = ipv4.Assign(devices);
    auto ue = Socket::CreateSocket(nodes.Get(0), UdpSocketFactory::GetTypeId());
    auto target = Socket::CreateSocket(nodes.Get(1), UdpSocketFactory::GetTypeId());
    constexpr uint16_t port = 5300;
    NS_ABORT_MSG_UNLESS(ue->Bind(InetSocketAddress(addresses.GetAddress(0), port)) == 0 &&
                            target->Bind(InetSocketAddress(addresses.GetAddress(1), port)) == 0 &&
                            ue->Connect(InetSocketAddress(addresses.GetAddress(1), port)) == 0 &&
                            target->Connect(InetSocketAddress(addresses.GetAddress(0), port)) == 0,
                        "Could not open the simulated UDP endpoints");

    auto root = secureai::GenerateSecret();
    Endpoint ueSecurity(root, {2, 1, 2}, secureai::Role::Ue);
    Endpoint targetSecurity(root, {2, 1, 2}, secureai::Role::Target);
    OPENSSL_cleanse(root.data(), root.size());
    const Time start = Seconds(1);
    const Time deadline = start + MilliSeconds(deadlineMs);
    constexpr uint64_t context = 4;
    uint64_t requestSequence = 0;
    std::string outcome = "pending";
    std::string targetOutcome = "missing";
    int64_t arrivalUs = -1;
    int64_t requestArrivalUs = -1;
    uint32_t linkPackets = 0;
    uint32_t linkBytes = 0;

    auto onLinkSend = [&](Ptr<const Packet> packet) {
        ++linkPackets;
        linkBytes += packet->GetSize();
    };
    for (uint32_t index = 0; index < devices.GetN(); ++index)
    {
        NS_ABORT_MSG_UNLESS(devices.Get(index)->TraceConnectWithoutContext(
                                "MacTx", Callback<void, Ptr<const Packet>>(onLinkSend)),
                            "Could not attach the point-to-point transmission trace");
    }

    auto onRequest = [&](Ptr<Socket> socket) {
        requestArrivalUs = (Simulator::Now() - start).GetMicroSeconds();
        const auto request = Receive(socket);
        if (!request)
        {
            targetOutcome = "malformed";
            return;
        }
        const auto nowMs = Simulator::Now().GetMilliSeconds();
        const auto verdict = targetSecurity.Verify(*request, nowMs, context);
        if (verdict != Verdict::Accepted)
        {
            targetOutcome = verdict == Verdict::Freshness ? "expired" : "rejected";
            return;
        }
        targetOutcome = "accepted";
        Send(socket, targetSecurity.Seal(nowMs, request->sequence));
    };
    auto onResponse = [&](Ptr<Socket> socket) {
        arrivalUs = (Simulator::Now() - start).GetMicroSeconds();
        const auto response = Receive(socket);
        if (outcome != "pending" || Simulator::Now() >= deadline)
        {
            return;
        }
        outcome = response && ueSecurity.Verify(*response, Simulator::Now().GetMilliSeconds(),
                                                 requestSequence) == Verdict::Accepted
                      ? "accepted"
                      : "rejected";
    };
    target->SetRecvCallback(Callback<void, Ptr<Socket>>(onRequest));
    ue->SetRecvCallback(Callback<void, Ptr<Socket>>(onResponse));
    Simulator::Schedule(start, [&]() {
        const auto request = ueSecurity.Seal(Simulator::Now().GetMilliSeconds(), context);
        requestSequence = request.sequence;
        Send(ue, request);
    });
    Simulator::Schedule(deadline, [&]() {
        if (outcome == "pending")
        {
            outcome = "timeout";
        }
    });
    Simulator::Stop(Seconds(2));
    Simulator::Run();

    std::cout << "transport one_way_ms=" << oneWayMs << " deadline_ms=" << deadlineMs
              << " outcome=" << outcome << " target=" << targetOutcome
              << " request_arrival_us=" << requestArrivalUs << " response_arrival_us=" << arrivalUs
              << " udp_payload_per_message_bytes=" << WireEnvelope{}.size()
              << " link_packets=" << linkPackets << " link_bytes=" << linkBytes << '\n';
    Simulator::Destroy();
    if ((!expectedOutcome.empty() && expectedOutcome != outcome) ||
        (!expectedTarget.empty() && expectedTarget != targetOutcome))
    {
        std::cerr << "Observed transport result differed from the expected fixture.\n";
        return 1;
    }
    return 0;
}
