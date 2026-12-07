#include "ns3/applications-module.h"
#include "ns3/core-module.h"
#include "ns3/internet-module.h"
#include "ns3/mobility-module.h"
#include "ns3/nr-module.h"

#include <cmath>
#include <iostream>
#include <set>
#include <string>

#ifdef SECUREAI_SECURITY
#include "async-verification.h"
#include "gated-a3.h"
#include "handover-security.h"
#include "handover-policy.h"
#include "udp-envelope.h"
#include "ns3/point-to-point-module.h"

#include <openssl/crypto.h>

#include <chrono>
#include <memory>
#include <stdexcept>
#endif

using namespace ns3;

int
main(int argc, char* argv[])
{
    double speedMps = 10.0;
    uint32_t seed = 1;
    uint64_t run = 1;
    std::string handoverMode = "off";
    std::string riskFixture = "none";
    std::string mobilityProfile = "steady";
    bool recordPhy = false;
    bool observeRecovery = false;
    bool networkAuth = false;
    bool threeGnb = false;
    uint32_t networkDelayMs = 10;
    uint32_t candidateValidityMs = 100;
    bool expectNetworkReject = false;
    CommandLine command(__FILE__);
    command.AddValue("speedMps", "UE speed along the positive x axis (0 to 30 m/s)", speedMps);
    command.AddValue("seed", "Positive simulation RNG seed", seed);
    command.AddValue("run", "Positive simulation RNG run number", run);
    command.AddValue("handover", "Handover mode (see project documentation)", handoverMode);
    command.AddValue("mobilityProfile", "Experimental movement: steady, drift, weave, or stop-go",
                     mobilityProfile);
    command.AddValue("recordPhy", "Record UE PHY measurements for the first two seconds", recordPhy);
    command.AddValue("observeRecovery", "Use the 19-second A3 recovery observation window",
                     observeRecovery);
#ifdef SECUREAI_SECURITY
    command.AddValue("riskFixture", "Synthetic policy input: none, low, or high", riskFixture);
    command.AddValue("networkAuth", "Use the experimental asynchronous UDP exchange", networkAuth);
    command.AddValue("threeGnb", "Three-cell reference with one provisioned neighbour", threeGnb);
    command.AddValue("networkDelayMs", "One-way propagation delay on the control link", networkDelayMs);
    command.AddValue("candidateValidityMs", "Maximum candidate age at confirmation", candidateValidityMs);
    command.AddValue("expectNetworkReject", "Assert that no network candidate is admitted",
                     expectNetworkReject);
#endif
    command.Parse(argc, argv);
    if (threeGnb && !networkAuth)
    {
        std::cerr << "The three-cell reference requires networkAuth.\n";
        return 2;
    }
    if (!std::isfinite(speedMps) || speedMps < 0 || speedMps > 30 || seed == 0 || run == 0)
    {
        std::cerr << "Expected speedMps in [0, 30] and positive seed and run values.\n";
        return 2;
    }
    bool secure = false;
#ifdef SECUREAI_SECURITY
    secure = handoverMode == "secure" || handoverMode == "secure-unprovisioned" ||
             handoverMode == "secure-invalid-key";
#endif
    if (handoverMode != "off" && handoverMode != "a3" && handoverMode != "a3-reject" && !secure)
    {
        std::cerr << "Unsupported handover mode for this build.\n";
        return 2;
    }
    if (riskFixture != "none" && (!secure || (riskFixture != "low" && riskFixture != "high")))
    {
        std::cerr << "Risk fixtures require a secure mode and a value of low or high.\n";
        return 2;
    }
    if ((networkAuth && (!secure ||
                         networkDelayMs > 200 || candidateValidityMs == 0 ||
                         candidateValidityMs > 100)) || (expectNetworkReject && !networkAuth))
    {
        std::cerr << "Invalid network authentication options.\n";
        return 2;
    }
    if (mobilityProfile != "steady" && mobilityProfile != "drift" &&
        mobilityProfile != "weave" && mobilityProfile != "stop-go")
    {
        std::cerr << "Unsupported mobility profile.\n";
        return 2;
    }
    const bool useA3 = handoverMode != "off";
    if (observeRecovery && !useA3)
    {
        std::cerr << "Recovery observation requires an A3 handover mode.\n";
        return 2;
    }
    const bool expectReview = handoverMode == "secure" && riskFixture == "high";
    const bool withholdTarget =
        handoverMode == "a3-reject" ||
        (secure && (handoverMode != "secure" || expectReview || expectNetworkReject));
    const uint32_t duration = observeRecovery ? 19 : (useA3 ? 9 : 3);
    RngSeedManager::SetSeed(seed);
    RngSeedManager::SetRun(run);

    NodeContainer gnbs;
    gnbs.Create(threeGnb ? 3 : 2);
    NodeContainer ues;
    ues.Create(1);
    MobilityHelper mobility;
    auto gnbPositions = CreateObject<ListPositionAllocator>();
    gnbPositions->Add(Vector(threeGnb ? -320 : 0, 0, 10));
    gnbPositions->Add(threeGnb ? Vector(150, 12, 10) : Vector(250, 0, 10));
    if (threeGnb)
        gnbPositions->Add(Vector(128, -12, 10));
    mobility.SetPositionAllocator(gnbPositions);
    mobility.SetMobilityModel("ns3::ConstantPositionMobilityModel");
    mobility.Install(gnbs);
    auto uePositions = CreateObject<ListPositionAllocator>();
    const double initialX = threeGnb ? 100 : 20;
    uePositions->Add(Vector(initialX, 0, 1.5));
    mobility.SetPositionAllocator(uePositions);
    mobility.SetMobilityModel("ns3::ConstantVelocityMobilityModel");
    mobility.Install(ues);
    auto ueMobility = ues.Get(0)->GetObject<ConstantVelocityMobilityModel>();
    ueMobility->SetVelocity(Vector(speedMps, 0, 0));
    auto setVelocityAt = [&](double time, double longitudinal, double lateral) {
        Simulator::Schedule(Seconds(time), &ConstantVelocityMobilityModel::SetVelocity,
                            ueMobility, Vector(longitudinal, lateral, 0));
    };
    if (mobilityProfile == "drift")
    {
        setVelocityAt(0.45, speedMps, 2);
        setVelocityAt(1.65, speedMps, 0);
    }
    else if (mobilityProfile == "weave")
    {
        setVelocityAt(0.45, speedMps, 12);
        setVelocityAt(0.75, speedMps, -12);
        setVelocityAt(1.05, speedMps, 12);
        setVelocityAt(1.35, speedMps, -12);
        setVelocityAt(1.65, speedMps, 0);
    }
    else if (mobilityProfile == "stop-go")
    {
        setVelocityAt(0.45, 0, 0);
        setVelocityAt(1.05, 2 * speedMps, 0);
        setVelocityAt(1.65, speedMps, 0);
    }

    auto epc = CreateObject<NrPointToPointEpcHelper>();
    auto nr = CreateObject<NrHelper>();
    auto beamforming = CreateObject<IdealBeamformingHelper>();
    beamforming->SetAttribute("BeamformingMethod",
                              TypeIdValue(DirectPathBeamforming::GetTypeId()));
    nr->SetEpcHelper(epc);
    nr->SetBeamformingHelper(beamforming);
    if (useA3)
    {
        nr->SetHandoverAlgorithmType(secure ? "secureai::GatedA3" : "ns3::NrA3RsrpHandoverAlgorithm");
        if (networkAuth)
            nr->SetHandoverAlgorithmAttribute("ObserveCandidateChanges", BooleanValue(true));
        nr->SetHandoverAlgorithmAttribute("Hysteresis", DoubleValue(1.5));
        nr->SetHandoverAlgorithmAttribute("TimeToTrigger", TimeValue(MilliSeconds(128)));
        if (handoverMode == "a3-reject")
        {
            nr->SetHandoverAlgorithmAttribute("MinTargetRsrpDbm", DoubleValue(-44));
        }
    }
    else
    {
        nr->SetHandoverAlgorithmType("ns3::NrNoOpHandoverAlgorithm");
    }
    nr->SetGnbPhyAttribute("TxPower", DoubleValue(30));
    nr->SetGnbPhyAttribute("Numerology", UintegerValue(1));
    nr->SetGnbPhyAttribute("Pattern", StringValue("DL|DL|DL|DL|S|UL|UL|UL|UL|UL|"));

    CcBwpCreator creator;
    auto band = creator.CreateOperationBandContiguousCc({3.5e9, 20e6, 1});
    auto channel = CreateObject<NrChannelHelper>();
    channel->ConfigureFactories("UMi", "LOS", "ThreeGpp");
    channel->SetPathlossAttribute("ShadowingEnabled", BooleanValue(false));
    channel->AssignChannelsToBands({band});
    auto bwps = CcBwpCreator::GetAllBwps({band});
    auto gnbDevices = nr->InstallGnbDevice(gnbs, bwps);
    if (threeGnb)
    {
        for (uint32_t i = 0; i < gnbs.GetN(); ++i)
        {
            auto pos = gnbs.Get(i)->GetObject<MobilityModel>()->GetPosition();
            std::cout << "gnb_position cell=" << DynamicCast<NrGnbNetDevice>(gnbDevices.Get(i))->GetCellId()
                      << " x=" << pos.x << " y=" << pos.y << '\n';
        }
    }
    auto ueDevices = nr->InstallUeDevice(ues, bwps);
    nr->AssignStreams({.gnbDevs = gnbDevices, .ueDevs = ueDevices});

    auto [remoteHost, remoteAddress] = epc->SetupRemoteHost("1Gb/s", 1500, MilliSeconds(1));
    InternetStackHelper internet;
    internet.Install(ues);
    auto ueIps = epc->AssignUeIpv4Address(ueDevices);
    auto ueDevice = DynamicCast<NrUeNetDevice>(ueDevices.Get(0));
    if (recordPhy)
    {
        auto onPhy = [ueMobility](uint16_t, uint16_t cell, double rsrp, double rsrq,
                                  bool serving, uint8_t) {
            if (Simulator::Now() < Seconds(2.0))
            {
                const auto velocity = ueMobility->GetVelocity();
                std::cout << "ue_phy time_ns=" << Simulator::Now().GetNanoSeconds()
                          << " cell_id=" << cell << " serving=" << serving << " rsrp_dbm=" << rsrp
                          << " rsrq_db=" << rsrq << " vx_mps=" << velocity.x
                          << " vy_mps=" << velocity.y << '\n';
            }
        };
        NS_ABORT_MSG_UNLESS(
            ueDevice->GetPhy(0)->TraceConnectWithoutContext(
                "ReportUeMeasurements",
                Callback<void, uint16_t, uint16_t, double, double, bool, uint8_t>(onPhy)),
            "Could not attach the UE PHY trace");
    }
    auto sourceGnb = DynamicCast<NrGnbNetDevice>(gnbDevices.Get(0));
    const auto targetCell = DynamicCast<NrGnbNetDevice>(gnbDevices.Get(1))->GetCellId();
    uint32_t dispatchedTransaction = 0;
    uint32_t securityAllows = 0;
    uint32_t referenceReports = 0;
    uint32_t dualReports = 0;
    uint32_t securityDenials = 0;
    uint32_t securityReviews = 0;
#ifdef SECUREAI_SECURITY
    std::optional<double> riskScore;
    if (riskFixture == "low")
    {
        riskScore = 0.1;
    }
    if (riskFixture == "high")
    {
        riskScore = 0.9;
    }
    std::unique_ptr<secureai::Endpoint> ueSecurity;
    std::unique_ptr<secureai::Endpoint> targetSecurity;
    std::unique_ptr<secureai::AsyncVerification> exchange;
    Ptr<Socket> ueControl;
    Ptr<Socket> targetControl;
    auto recordDecision = [&](bool verified, uint16_t target, const char* reason,
                              std::optional<double> verificationUs, uint32_t id = 0) {
        const auto action = secureai::DecideHandover(verified, riskScore);
        const char* policyAction = "reject";
        if (action == secureai::HandoverAction::Allow)
        {
            policyAction = "allow";
            ++securityAllows;
        }
        else if (action == secureai::HandoverAction::Review)
        {
            policyAction = "review";
            ++securityReviews;
        }
        else
        {
            ++securityDenials;
        }
        std::cout << "security_decision time_ns=" << Simulator::Now().GetNanoSeconds()
                  << " time_ms=" << Simulator::Now().GetMilliSeconds()
                  << " target_cell_id=" << target << " reason=" << reason
                  << " policy_action=" << policyAction << " risk_fixture=" << riskFixture;
        if (id)
            std::cout << " transaction_id=" << id;
        if (verificationUs)
        {
            std::cout << " verification_host_us=" << *verificationUs;
        }
        std::cout << '\n';
        return action == secureai::HandoverAction::Allow;
    };
    if (secure)
    {
        const secureai::LinkIdentity link{ueDevice->GetImsi(), sourceGnb->GetCellId(), targetCell};
        if (handoverMode != "secure-unprovisioned")
        {
            auto root = secureai::GenerateSecret();
            ueSecurity = std::make_unique<secureai::Endpoint>(root, link, secureai::Role::Ue);
            if (handoverMode == "secure-invalid-key")
            {
                OPENSSL_cleanse(root.data(), root.size());
                root = secureai::GenerateSecret();
            }
            targetSecurity = std::make_unique<secureai::Endpoint>(root, link, secureai::Role::Target);
            OPENSSL_cleanse(root.data(), root.size());
        }
        PointerValue algorithm;
        sourceGnb->GetAttribute("NrHandoverAlgorithm", algorithm);
        auto gate = algorithm.Get<secureai::GatedA3>();
        NS_ABORT_MSG_UNLESS(gate, "Could not configure the security gate");
        if (threeGnb)
        {
            gate->observeA3 = [&](uint16_t rnti, const NrRrcSap::MeasResults& report) {
                ++referenceReports;
                std::set<uint16_t> eligible;
                const auto pos = ueMobility->GetPosition();
                for (const auto& cell : report.measResultListEutra)
                {
                    // In this pinned profile both admission floors are range zero.
                    if (report.haveMeasResultNeighCells && cell.haveRsrpResult && cell.rsrpResult > 0 &&
                        cell.physCellId != sourceGnb->GetCellId())
                    {
                        eligible.insert(cell.physCellId);
                        std::cout << "a3_neighbour report=" << referenceReports << " time_ns="
                                  << Simulator::Now().GetNanoSeconds() << " rnti=" << rnti
                                  << " source=" << sourceGnb->GetCellId() << " cell=" << cell.physCellId
                                  << " rsrp_range=" << unsigned(cell.rsrpResult)
                                  << " serving_rsrp_range=" << unsigned(report.measResultPCell.rsrpResult)
                                  << " ue_x=" << pos.x << " ue_y=" << pos.y << '\n';
                    }
                }
                dualReports += eligible.size() == 2;
            };
        }
        if (networkAuth)
        {
            NodeContainer proxies;
            proxies.Create(2);
            PointToPointHelper controlLink;
            controlLink.SetDeviceAttribute("DataRate", StringValue("10Mbps"));
            controlLink.SetChannelAttribute("Delay", TimeValue(MilliSeconds(networkDelayMs)));
            auto controlDevices = controlLink.Install(proxies);
            internet.Install(proxies);
            Ipv4AddressHelper controlAddresses;
            controlAddresses.SetBase("10.20.0.0", "255.255.255.0");
            auto controlIps = controlAddresses.Assign(controlDevices);
            constexpr uint16_t controlPort = 5300;
            ueControl = Socket::CreateSocket(proxies.Get(0), UdpSocketFactory::GetTypeId());
            targetControl = Socket::CreateSocket(proxies.Get(1), UdpSocketFactory::GetTypeId());
            InetSocketAddress ueAddress(controlIps.GetAddress(0), controlPort);
            InetSocketAddress targetAddress(controlIps.GetAddress(1), controlPort);
            NS_ABORT_MSG_UNLESS(ueControl->Bind(ueAddress) == 0 &&
                                    targetControl->Bind(targetAddress) == 0 &&
                                    ueControl->Connect(targetAddress) == 0 &&
                                    targetControl->Connect(ueAddress) == 0,
                                "Could not configure network authentication sockets");
            const auto sourceCell = sourceGnb->GetCellId();
            auto connected = [ueDevice, sourceCell](uint16_t rnti) {
                const auto rrc = ueDevice->GetRrc();
                return rrc->GetCellId() == sourceCell && rrc->GetRnti() == rnti &&
                       rrc->GetState() == NrUeRrc::CONNECTED_NORMALLY;
            };
            auto decide = [&, gate = PeekPointer(gate)](
                              const secureai::AsyncVerification::Transaction& tx,
                              bool verified, const char* reason) {
                std::cout << "network_auth transaction_id=" << tx.id << " elapsed_us="
                          << (Simulator::Now() - tx.started).GetMicroSeconds()
                          << " result=" << reason << '\n';
                if (recordDecision(verified, tx.target, reason, tx.cryptoUs, tx.id))
                {
                    dispatchedTransaction = tx.id;
                    gate->StartVerifiedHandover(tx.rnti, tx.target);
                }
            };
            exchange = std::make_unique<secureai::AsyncVerification>(
                ueSecurity.get(), targetSecurity.get(), targetCell, MilliSeconds(candidateValidityMs),
                connected, [&](uint32_t id, const secureai::Envelope& request) {
                    return secureai::SendEnvelope(ueControl, request, id);
                }, decide);
            auto onRequest = [&](Ptr<Socket> socket) {
                uint32_t id;
                if (auto request = secureai::ReceiveEnvelope(socket, &id))
                    exchange->Request(id, *request, ueDevice->GetRrc()->GetRnti(),
                                      [socket](uint32_t tx, const secureai::Envelope& response) {
                                          return secureai::SendEnvelope(socket, response, tx);
                                      });
            };
            auto onConfirmation = [&](Ptr<Socket> socket) {
                uint32_t id;
                if (auto reply = secureai::ReceiveEnvelope(socket, &id))
                    exchange->Confirmation(id, *reply);
            };
            targetControl->SetRecvCallback(Callback<void, Ptr<Socket>>(onRequest));
            ueControl->SetRecvCallback(Callback<void, Ptr<Socket>>(onConfirmation));
            gate->requestVerification = [&](uint16_t rnti, uint16_t target) {
                if (!dispatchedTransaction)
                    exchange->Nominate(rnti, target);
            };
            gate->withdraw = [&](uint16_t rnti) { exchange->Withdraw(rnti); };
            auto onState = [&](uint64_t, uint16_t, uint16_t, NrUeRrc::State, NrUeRrc::State state) {
                if (state != NrUeRrc::CONNECTED_NORMALLY)
                {
                    exchange->ConnectionLost();
                    if (state != NrUeRrc::CONNECTED_HANDOVER)
                        dispatchedTransaction = 0;
                }
            };
            NS_ABORT_MSG_UNLESS(ueDevice->GetRrc()->TraceConnectWithoutContext(
                "StateTransition", Callback<void, uint64_t, uint16_t, uint16_t,
                                            NrUeRrc::State, NrUeRrc::State>(onState)),
                "Could not observe UE serving context");
        }
        else
        {
            gate->authorize = [&](uint16_t rnti, uint16_t target) {
                const auto now = Simulator::Now().GetMilliSeconds();
                const char* reason = "unprovisioned";
                bool verified = false;
                const auto verificationStart = std::chrono::steady_clock::now();
                if (targetSecurity && target == targetCell && ueDevice->GetRrc()->GetRnti() == rnti)
                {
                    reason = "verification_failed";
                    try
                    {
                        const auto request = ueSecurity->Seal(now, rnti);
                        if (targetSecurity->Verify(request, now, rnti) == secureai::Verdict::Accepted)
                        {
                            const auto response = targetSecurity->Seal(now, request.sequence);
                            verified = ueSecurity->Verify(response, now, request.sequence) ==
                                       secureai::Verdict::Accepted;
                        }
                    }
                    catch (const std::runtime_error&)
                    {
                        reason = "crypto_error";
                    }
                }
                const auto verificationUs = std::chrono::duration<double, std::micro>(
                    std::chrono::steady_clock::now() - verificationStart).count();
                if (verified)
                {
                    reason = "mutually_verified";
                }
                return recordDecision(verified, target, reason, verificationUs);
            };
        }
    }
#endif
    uint16_t initialCell = 0;
    uint16_t lastEstablishedCell = 0;
    uint32_t connections = 0;
    auto onConnection = [&](uint64_t imsi, uint16_t cell, uint16_t rnti) {
        lastEstablishedCell = cell;
        if (++connections == 1)
        {
            initialCell = cell;
        }
        std::cout << "rrc_connection"
                  << " time_s=" << Simulator::Now().GetSeconds() << " imsi=" << imsi
                  << " cell_id=" << cell << " rnti=" << rnti;
        if (observeRecovery || threeGnb)
        {
            std::cout << " time_ns=" << Simulator::Now().GetNanoSeconds();
        }
        std::cout << '\n';
    };
    const bool traceConnected = ueDevice->GetRrc()->TraceConnectWithoutContext(
        "ConnectionEstablished",
        Callback<void, uint64_t, uint16_t, uint16_t>(onConnection));
    NS_ABORT_MSG_UNLESS(traceConnected, "Could not attach the RRC connection trace");
    uint32_t starts = 0;
    uint32_t completions = 0;
    uint32_t rxAfterHandover = 0;
    uint32_t targetReports = 0;
    uint16_t completedCell = 0;
    Time handoverStart;
    uint32_t linkFailures = 0;
    Time lastRx;
    Time maxRxGap;
    Time rxBeforeFirstFailure;
    Time rxAfterFirstFailure;
    if (observeRecovery || threeGnb)
    {
        auto onLinkFailure = [&](uint64_t, uint16_t cell, uint16_t) {
            if (++linkFailures == 1)
            {
                rxBeforeFirstFailure = lastRx;
            }
            std::cout << "rrc_link_failure time_ns=" << Simulator::Now().GetNanoSeconds()
                      << " cell_id=" << cell << '\n';
        };
        NS_ABORT_MSG_UNLESS(ueDevice->GetRrc()->TraceConnectWithoutContext(
                                "RadioLinkFailure",
                                Callback<void, uint64_t, uint16_t, uint16_t>(onLinkFailure)),
                            "Could not attach the radio link failure trace");
    }
    if (useA3)
    {
        nr->AddX2Interface(gnbs);
        auto onStart = [&](uint64_t imsi, uint16_t source, uint16_t, uint16_t target) {
            ++starts;
            handoverStart = Simulator::Now();
            std::cout << "handover_start time_s=" << handoverStart.GetSeconds()
                      << " imsi=" << imsi << " source_cell_id=" << source
                      << " target_cell_id=" << target;
            if (networkAuth)
                std::cout << " transaction_id=" << dispatchedTransaction;
            std::cout << '\n';
        };
        auto onComplete = [&](uint64_t imsi, uint16_t cell, uint16_t) {
            ++completions;
            completedCell = cell;
            std::cout << "handover_complete time_s=" << Simulator::Now().GetSeconds()
                      << " imsi=" << imsi << " cell_id=" << cell
                      << " rrc_latency_ms="
                      << (Simulator::Now() - handoverStart).GetSeconds() * 1000;
            if (networkAuth)
            {
                std::cout << " transaction_id=" << dispatchedTransaction;
                dispatchedTransaction = 0;
            }
            std::cout << '\n';
        };
        auto onMeasurement = [&](uint64_t, uint16_t cell, uint16_t,
                                 NrRrcSap::MeasurementReport report) {
            for (const auto& neighbour : report.measResults.measResultListEutra)
            {
                if (neighbour.physCellId == targetCell && neighbour.haveRsrpResult)
                {
                    ++targetReports;
                    std::cout << "target_measurement time_ns=" << Simulator::Now().GetNanoSeconds()
                              << " source_cell_id=" << cell << " target_cell_id=" << targetCell
                              << " source_rsrp_range="
                              << static_cast<unsigned>(report.measResults.measResultPCell.rsrpResult)
                              << " target_rsrp_range=" << static_cast<unsigned>(neighbour.rsrpResult);
                    if (neighbour.haveRsrqResult)
                    {
                        std::cout << " target_rsrq_range="
                                  << static_cast<unsigned>(neighbour.rsrqResult);
                    }
                    std::cout << '\n';
                    break;
                }
            }
        };
        NS_ABORT_MSG_UNLESS(
            sourceGnb->GetRrc()->TraceConnectWithoutContext(
                "RecvMeasurementReport",
                Callback<void, uint64_t, uint16_t, uint16_t, NrRrcSap::MeasurementReport>(
                    onMeasurement)),
            "Could not attach the source measurement trace");
        NS_ABORT_MSG_UNLESS(ueDevice->GetRrc()->TraceConnectWithoutContext(
                                "HandoverStart",
                                Callback<void, uint64_t, uint16_t, uint16_t, uint16_t>(onStart)),
                            "Could not attach the handover start trace");
        NS_ABORT_MSG_UNLESS(ueDevice->GetRrc()->TraceConnectWithoutContext(
                                "HandoverEndOk",
                                Callback<void, uint64_t, uint16_t, uint16_t>(onComplete)),
                            "Could not attach the handover completion trace");
    }
    nr->AttachToGnb(ueDevice, sourceGnb);

    constexpr uint16_t port = 5000;
    constexpr uint32_t packetSize = 512;
    UdpServerHelper receiver(port);
    auto receiverApps = receiver.Install(ues.Get(0));
    receiverApps.Start(Seconds(0));
    if (useA3)
    {
        auto onReceive = [&](Ptr<const Packet>, const Address&, const Address&) {
            if (observeRecovery)
            {
                const Time now = Simulator::Now();
                if (lastRx.IsStrictlyPositive() && now - lastRx > maxRxGap)
                {
                    maxRxGap = now - lastRx;
                }
                lastRx = now;
                if (linkFailures > 0 && !rxAfterFirstFailure.IsStrictlyPositive())
                {
                    rxAfterFirstFailure = now;
                }
            }
            if (completions > 0 && ueDevice->GetRrc()->GetCellId() == targetCell)
            {
                ++rxAfterHandover;
            }
        };
        NS_ABORT_MSG_UNLESS(receiverApps.Get(0)->TraceConnectWithoutContext(
                                "RxWithAddresses",
                                Callback<void, Ptr<const Packet>, const Address&, const Address&>(
                                    onReceive)),
                            "Could not attach the UDP receive trace");
    }
    UdpClientHelper sender(ueIps.GetAddress(0), port);
    sender.SetAttribute("PacketSize", UintegerValue(packetSize));
    sender.SetAttribute("Interval", TimeValue(MilliSeconds(10)));
    sender.SetAttribute("MaxPackets", UintegerValue((duration - 1) * 100));
    auto senderApps = sender.Install(remoteHost);
    senderApps.Start(Seconds(0.5));
    senderApps.Stop(Seconds(duration - 0.5));
    Simulator::Stop(Seconds(duration));
    Simulator::Run();

    const auto sent = DynamicCast<UdpClient>(senderApps.Get(0))->GetTotalTx() / packetSize;
    const auto received = DynamicCast<UdpServer>(receiverApps.Get(0))->GetReceived();
    const double finalX = ueMobility->GetPosition().x;
    const auto expectedCell = sourceGnb->GetCellId();
    std::cout << "baseline seed=" << seed << " run=" << run << " speed_mps=" << speedMps
              << " ue_start_x_m=" << initialX << " ue_end_x_m=" << finalX << " source_cell_id=" << expectedCell
              << " tx_packets=" << sent << " rx_packets=" << received << '\n';
    const uint16_t finalCell = ueDevice->GetRrc()->GetCellId();
    bool passed = initialCell == expectedCell && initialCell != 0 && sent > 0 &&
                  received > 0 && received <= sent &&
                  std::abs(finalX - (initialX + duration * speedMps)) < 1e-6;
    if (useA3)
    {
        std::cout << "handover_summary mode=" << handoverMode
                  << " target_reports=" << targetReports << " starts=" << starts
                  << " completions=" << completions << " final_cell_id=" << finalCell
                  << " rx_after_handover=" << rxAfterHandover << '\n';
        if (threeGnb)
        {
            std::cout << "reference_summary reports=" << referenceReports << " dual_reports=" << dualReports << '\n';
            passed = passed && dualReports > 0;
        }
        passed = passed && targetReports > 0;
        if (withholdTarget)
        {
            passed = passed && starts == 0 && completions == 0 &&
                     (observeRecovery || finalCell == expectedCell ||
                      (threeGnb && connections > 1 && linkFailures > 0 && finalCell == lastEstablishedCell));
        }
        else
        {
            passed = passed && starts == 1 && completions == 1 && completedCell == targetCell &&
                     finalCell == targetCell && rxAfterHandover > 0;
        }
    }
    if (observeRecovery)
    {
        std::cout << "recovery_summary connections=" << connections
                  << " link_failures=" << linkFailures << " max_rx_gap_ns=" << maxRxGap.GetNanoSeconds()
                  << " rx_before_first_failure_ns=" << rxBeforeFirstFailure.GetNanoSeconds()
                  << " rx_after_first_failure_ns=" << rxAfterFirstFailure.GetNanoSeconds() << '\n';
    }
    if (secure)
    {
        std::cout << "policy_summary allowed=" << securityAllows << " rejected=" << securityDenials
                  << " review=" << securityReviews << '\n';
        const auto decisions = securityAllows + securityDenials + securityReviews;
        passed = passed && (networkAuth ? decisions > 0 && decisions <= (threeGnb ? referenceReports : targetReports)
                                         : decisions == targetReports);
        if (expectReview)
        {
            passed = passed && securityReviews > 0 && securityReviews == decisions;
        }
        else if (withholdTarget)
        {
            passed = passed && securityDenials > 0 && securityDenials == decisions;
        }
        else
        {
            passed = passed && securityAllows == 1 && (threeGnb || securityAllows == decisions);
        }
    }
    Simulator::Destroy();
    if (!passed)
    {
        std::cerr << "Baseline verification failed.\n";
        return 1;
    }
    return 0;
}
