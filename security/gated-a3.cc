#include "gated-a3.h"

namespace secureai
{

NS_OBJECT_ENSURE_REGISTERED(GatedA3);

ns3::TypeId
GatedA3::GetTypeId()
{
    static ns3::TypeId tid = ns3::TypeId("secureai::GatedA3")
                                 .SetParent<ns3::NrA3RsrpHandoverAlgorithm>()
                                 .AddConstructor<GatedA3>();
    return tid;
}

void
GatedA3::SetNrHandoverManagementSapUser(ns3::NrHandoverManagementSapUser* user)
{
    m_rrc = user;
    NrA3RsrpHandoverAlgorithm::SetNrHandoverManagementSapUser(this);
}

std::vector<uint8_t>
GatedA3::AddUeMeasReportConfigForHandover(ns3::NrRrcSap::ReportConfigEutra config)
{
    return m_rrc->AddUeMeasReportConfigForHandover(config);
}

void
GatedA3::TriggerHandover(uint16_t rnti, uint16_t target)
{
    if (authorize && authorize(rnti, target))
    {
        m_rrc->TriggerHandover(rnti, target);
    }
}

} // namespace secureai
