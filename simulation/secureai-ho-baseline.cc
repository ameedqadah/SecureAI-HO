#include "ns3/applications-module.h"
#include "ns3/core-module.h"
#include "ns3/internet-module.h"
#include "ns3/mobility-module.h"
#include "ns3/nr-module.h"

#include <cmath>
#include <iostream>

using namespace ns3;

int
main(int argc, char* argv[])
{
    double speedMps = 10.0;
    uint32_t seed = 1;
    uint64_t run = 1;
    CommandLine command(__FILE__);
    command.AddValue("speedMps", "UE speed along the positive x axis (0 to 30 m/s)", speedMps);
    command.AddValue("seed", "Positive simulation RNG seed", seed);
    command.AddValue("run", "Positive simulation RNG run number", run);
    command.Parse(argc, argv);
    if (!std::isfinite(speedMps) || speedMps < 0 || speedMps > 30 || seed == 0 || run == 0)
    {
        std::cerr << "Expected speedMps in [0, 30] and positive seed and run values.\n";
        return 2;
    }
    RngSeedManager::SetSeed(seed);
    RngSeedManager::SetRun(run);

    NodeContainer gnbs;
    gnbs.Create(2);
    NodeContainer ues;
    ues.Create(1);
    MobilityHelper mobility;
    auto gnbPositions = CreateObject<ListPositionAllocator>();
    gnbPositions->Add(Vector(0, 0, 10));
    gnbPositions->Add(Vector(250, 0, 10));
    mobility.SetPositionAllocator(gnbPositions);
    mobility.SetMobilityModel("ns3::ConstantPositionMobilityModel");
    mobility.Install(gnbs);
    auto uePositions = CreateObject<ListPositionAllocator>();
    uePositions->Add(Vector(20, 0, 1.5));
    mobility.SetPositionAllocator(uePositions);
    mobility.SetMobilityModel("ns3::ConstantVelocityMobilityModel");
    mobility.Install(ues);
    auto ueMobility = ues.Get(0)->GetObject<ConstantVelocityMobilityModel>();
    ueMobility->SetVelocity(Vector(speedMps, 0, 0));

    auto epc = CreateObject<NrPointToPointEpcHelper>();
    auto nr = CreateObject<NrHelper>();
    auto beamforming = CreateObject<IdealBeamformingHelper>();
    beamforming->SetAttribute("BeamformingMethod",
                              TypeIdValue(DirectPathBeamforming::GetTypeId()));
    nr->SetEpcHelper(epc);
    nr->SetBeamformingHelper(beamforming);
    nr->SetHandoverAlgorithmType("ns3::NrNoOpHandoverAlgorithm");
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
    auto ueDevices = nr->InstallUeDevice(ues, bwps);
    nr->AssignStreams({.gnbDevs = gnbDevices, .ueDevs = ueDevices});

    auto [remoteHost, remoteAddress] = epc->SetupRemoteHost("1Gb/s", 1500, MilliSeconds(1));
    InternetStackHelper internet;
    internet.Install(ues);
    auto ueIps = epc->AssignUeIpv4Address(ueDevices);
    auto ueDevice = DynamicCast<NrUeNetDevice>(ueDevices.Get(0));
    auto sourceGnb = DynamicCast<NrGnbNetDevice>(gnbDevices.Get(0));
    uint16_t connectedCell = 0;
    auto onConnection = [&connectedCell](uint64_t imsi, uint16_t cell, uint16_t rnti) {
        connectedCell = cell;
        std::cout << "rrc_connection"
                  << " time_s=" << Simulator::Now().GetSeconds() << " imsi=" << imsi
                  << " cell_id=" << cell << " rnti=" << rnti << '\n';
    };
    const bool traceConnected = ueDevice->GetRrc()->TraceConnectWithoutContext(
        "ConnectionEstablished",
        Callback<void, uint64_t, uint16_t, uint16_t>(onConnection));
    NS_ABORT_MSG_UNLESS(traceConnected, "Could not attach the RRC connection trace");
    nr->AttachToGnb(ueDevice, sourceGnb);

    constexpr uint16_t port = 5000;
    constexpr uint32_t packetSize = 512;
    UdpServerHelper receiver(port);
    auto receiverApps = receiver.Install(ues.Get(0));
    receiverApps.Start(Seconds(0));
    UdpClientHelper sender(ueIps.GetAddress(0), port);
    sender.SetAttribute("PacketSize", UintegerValue(packetSize));
    sender.SetAttribute("Interval", TimeValue(MilliSeconds(10)));
    sender.SetAttribute("MaxPackets", UintegerValue(200));
    auto senderApps = sender.Install(remoteHost);
    senderApps.Start(Seconds(0.5));
    senderApps.Stop(Seconds(2.5));
    Simulator::Stop(Seconds(3));
    Simulator::Run();

    const auto sent = DynamicCast<UdpClient>(senderApps.Get(0))->GetTotalTx() / packetSize;
    const auto received = DynamicCast<UdpServer>(receiverApps.Get(0))->GetReceived();
    const double finalX = ueMobility->GetPosition().x;
    const auto expectedCell = sourceGnb->GetCellId();
    std::cout << "baseline seed=" << seed << " run=" << run << " speed_mps=" << speedMps
              << " ue_start_x_m=20 ue_end_x_m=" << finalX << " source_cell_id=" << expectedCell
              << " tx_packets=" << sent << " rx_packets=" << received << '\n';
    const bool passed = connectedCell == expectedCell && connectedCell != 0 && sent > 0 &&
                        received > 0 && received <= sent &&
                        std::abs(finalX - (20 + 3 * speedMps)) < 1e-6;
    Simulator::Destroy();
    if (!passed)
    {
        std::cerr << "Baseline verification failed.\n";
        return 1;
    }
    return 0;
}
