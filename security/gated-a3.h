#pragma once

#include "ns3/nr-a3-rsrp-handover-algorithm.h"

#include <functional>

namespace secureai
{

class GatedA3 : public ns3::NrA3RsrpHandoverAlgorithm,
                private ns3::NrHandoverManagementSapUser
{
  public:
    static ns3::TypeId GetTypeId();
    void SetNrHandoverManagementSapUser(ns3::NrHandoverManagementSapUser* user) override;

    std::function<bool(uint16_t, uint16_t)> authorize;
    std::function<void(uint16_t, uint16_t)> requestVerification;
    std::function<void(uint16_t)> withdraw;
    std::function<void(uint16_t, const ns3::NrRrcSap::MeasResults&)> observeA3;
    void StartVerifiedHandover(uint16_t rnti, uint16_t target);

  private:
    void DoReportUeMeas(uint16_t rnti, ns3::NrRrcSap::MeasResults results) override;
    bool m_observeCandidates{};
    bool m_nominated{};
    std::vector<uint8_t> m_reportIds;
    std::vector<uint8_t> AddUeMeasReportConfigForHandover(
        ns3::NrRrcSap::ReportConfigEutra config) override;
    void TriggerHandover(uint16_t rnti, uint16_t target) override;

    ns3::NrHandoverManagementSapUser* m_rrc{nullptr};
};

} // namespace secureai
