#include "handover-security.h"

#include <openssl/crypto.h>
#include <openssl/evp.h>
#include <openssl/kdf.h>
#include <openssl/rand.h>

#include <algorithm>
#include <limits>
#include <memory>
#include <stdexcept>
#include <string_view>

namespace secureai
{
namespace
{

using Bytes = std::array<unsigned char, 8>;
using Cipher = std::unique_ptr<EVP_CIPHER_CTX, decltype(&EVP_CIPHER_CTX_free)>;

Bytes
Encode(uint64_t value)
{
    Bytes bytes{};
    for (auto it = bytes.rbegin(); it != bytes.rend(); ++it)
    {
        *it = static_cast<unsigned char>(value);
        value >>= 8;
    }
    return bytes;
}

void
Require(bool success)
{
    if (!success)
    {
        throw std::runtime_error("OpenSSL handover security operation failed");
    }
}

Secret
Derive(const Secret& root, LinkIdentity link, Role sender)
{
    constexpr std::string_view domain = "SecureAI-HO/v1";
    std::array<unsigned char, 25> info{};
    const auto ue = Encode(link.ue);
    const auto source = Encode(link.source);
    const auto target = Encode(link.target);
    std::copy(ue.begin(), ue.end(), info.begin());
    std::copy(source.begin(), source.end(), info.begin() + 8);
    std::copy(target.begin(), target.end(), info.begin() + 16);
    info.back() = static_cast<unsigned char>(sender);

    std::unique_ptr<EVP_PKEY_CTX, decltype(&EVP_PKEY_CTX_free)> kdf(
        EVP_PKEY_CTX_new_id(EVP_PKEY_HKDF, nullptr), EVP_PKEY_CTX_free);
    Secret key{};
    size_t length = key.size();
    Require(kdf && EVP_PKEY_derive_init(kdf.get()) == 1 &&
            EVP_PKEY_CTX_set_hkdf_md(kdf.get(), EVP_sha256()) == 1 &&
            EVP_PKEY_CTX_set1_hkdf_salt(
                kdf.get(), reinterpret_cast<const unsigned char*>(domain.data()), domain.size()) ==
                1 &&
            EVP_PKEY_CTX_set1_hkdf_key(kdf.get(), root.data(), root.size()) == 1 &&
            EVP_PKEY_CTX_add1_hkdf_info(kdf.get(), info.data(), info.size()) == 1 &&
            EVP_PKEY_derive(kdf.get(), key.data(), &length) == 1 && length == key.size());
    return key;
}

std::array<unsigned char, 12>
Nonce(uint64_t sequence)
{
    std::array<unsigned char, 12> nonce{};
    const auto counter = Encode(sequence);
    std::copy(counter.begin(), counter.end(), nonce.begin() + 4);
    return nonce;
}

} // namespace

Secret
GenerateSecret()
{
    Secret root{};
    Require(RAND_priv_bytes(root.data(), root.size()) == 1);
    return root;
}

Endpoint::Endpoint(const Secret& root, LinkIdentity link, Role role)
    : m_sendKey(Derive(root, link, role)),
      m_receiveKey(Derive(root, link, role == Role::Ue ? Role::Target : Role::Ue))
{
}

Endpoint::~Endpoint()
{
    OPENSSL_cleanse(m_sendKey.data(), m_sendKey.size());
    OPENSSL_cleanse(m_receiveKey.data(), m_receiveKey.size());
}

Envelope
Endpoint::Seal(uint64_t nowMs, uint64_t context)
{
    if (m_sent == std::numeric_limits<uint64_t>::max())
    {
        throw std::overflow_error("Handover sequence exhausted");
    }
    Envelope message{++m_sent, nowMs, {}, {}};
    const auto nonce = Nonce(message.sequence);
    const auto timestamp = Encode(message.issuedMs);
    const auto payload = Encode(context);
    Cipher cipher(EVP_CIPHER_CTX_new(), EVP_CIPHER_CTX_free);
    int written = 0;
    std::array<unsigned char, EVP_MAX_BLOCK_LENGTH> tail{};
    Require(cipher &&
            EVP_EncryptInit_ex(cipher.get(), EVP_aes_256_gcm(), nullptr, m_sendKey.data(),
                               nonce.data()) == 1 &&
            EVP_EncryptUpdate(cipher.get(), nullptr, &written, timestamp.data(), timestamp.size()) ==
                1 &&
            EVP_EncryptUpdate(cipher.get(), message.ciphertext.data(), &written, payload.data(),
                              payload.size()) == 1 &&
            written == static_cast<int>(payload.size()) &&
            EVP_EncryptFinal_ex(cipher.get(), tail.data(), &written) == 1 && written == 0 &&
            EVP_CIPHER_CTX_ctrl(cipher.get(), EVP_CTRL_GCM_GET_TAG, message.tag.size(),
                                message.tag.data()) == 1);
    return message;
}

Verdict
Endpoint::Verify(const Envelope& message, uint64_t nowMs, uint64_t expectedContext)
{
    const auto nonce = Nonce(message.sequence);
    const auto timestamp = Encode(message.issuedMs);
    auto tag = message.tag;
    Bytes payload{};
    Cipher cipher(EVP_CIPHER_CTX_new(), EVP_CIPHER_CTX_free);
    int written = 0;
    Require(cipher &&
            EVP_DecryptInit_ex(cipher.get(), EVP_aes_256_gcm(), nullptr, m_receiveKey.data(),
                               nonce.data()) == 1 &&
            EVP_DecryptUpdate(cipher.get(), nullptr, &written, timestamp.data(), timestamp.size()) ==
                1 &&
            EVP_DecryptUpdate(cipher.get(), payload.data(), &written, message.ciphertext.data(),
                              message.ciphertext.size()) == 1 &&
            written == static_cast<int>(payload.size()) &&
            EVP_CIPHER_CTX_ctrl(cipher.get(), EVP_CTRL_GCM_SET_TAG, tag.size(), tag.data()) == 1);
    std::array<unsigned char, EVP_MAX_BLOCK_LENGTH> tail{};
    if (EVP_DecryptFinal_ex(cipher.get(), tail.data(), &written) != 1)
    {
        return Verdict::Integrity;
    }
    constexpr uint64_t maxAgeMs = 100;
    if (message.issuedMs > nowMs || nowMs - message.issuedMs > maxAgeMs)
    {
        return Verdict::Freshness;
    }
    if (message.sequence <= m_received)
    {
        return Verdict::Sequence;
    }
    if (payload != Encode(expectedContext))
    {
        return Verdict::Context;
    }
    m_received = message.sequence;
    return Verdict::Accepted;
}

} // namespace secureai
