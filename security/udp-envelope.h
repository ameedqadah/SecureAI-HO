#pragma once

#include "handover-security.h"
#include "ns3/packet.h"
#include "ns3/socket.h"
#include "ns3/flow-id-tag.h"

#include <algorithm>
#include <optional>

namespace secureai
{

inline constexpr uint32_t EnvelopeBytes = 40;
using WireEnvelope = std::array<uint8_t, EnvelopeBytes>;

inline void
WriteInteger(WireEnvelope& bytes, size_t offset, uint64_t value)
{
    for (size_t i = offset + 8; i > offset; --i)
    {
        bytes[i - 1] = static_cast<uint8_t>(value);
        value >>= 8;
    }
}

inline uint64_t
ReadInteger(const WireEnvelope& bytes, size_t offset)
{
    uint64_t value = 0;
    for (size_t i = offset; i < offset + 8; ++i)
    {
        value = (value << 8) | bytes[i];
    }
    return value;
}

inline bool
SendEnvelope(ns3::Ptr<ns3::Socket> socket, const Envelope& message, uint32_t transactionId = 0)
{
    WireEnvelope wire{};
    WriteInteger(wire, 0, message.sequence);
    WriteInteger(wire, 8, message.issuedMs);
    std::copy(message.ciphertext.begin(), message.ciphertext.end(), wire.begin() + 16);
    std::copy(message.tag.begin(), message.tag.end(), wire.begin() + 24);
    auto packet = ns3::Create<ns3::Packet>(wire.data(), wire.size());
    if (transactionId)
        packet->AddPacketTag(ns3::FlowIdTag(transactionId));
    return socket->Send(packet) == static_cast<int>(wire.size());
}

inline std::optional<Envelope>
ReceiveEnvelope(ns3::Ptr<ns3::Socket> socket, uint32_t* transactionId = nullptr)
{
    auto packet = socket->Recv();
    WireEnvelope wire{};
    if (!packet || packet->GetSize() != wire.size())
    {
        return std::nullopt;
    }
    if (transactionId)
    {
        ns3::FlowIdTag tag;
        if (!packet->PeekPacketTag(tag) || tag.GetFlowId() == 0)
            return std::nullopt;
        *transactionId = tag.GetFlowId();
    }
    packet->CopyData(wire.data(), wire.size());
    Envelope message{ReadInteger(wire, 0), ReadInteger(wire, 8), {}, {}};
    std::copy_n(wire.begin() + 16, message.ciphertext.size(), message.ciphertext.begin());
    std::copy_n(wire.begin() + 24, message.tag.size(), message.tag.begin());
    return message;
}

} // namespace secureai
