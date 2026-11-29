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

  private:
    std::vector<uint8_t> AddUeMeasReportConfigForHandover(
        ns3::NrRrcSap::ReportConfigEutra config) override;
    void TriggerHandover(uint16_t rnti, uint16_t target) override;

    ns3::NrHandoverManagementSapUser* m_rrc{nullptr};
};

} // namespace secureai
