#include "gated-a3.h"
#include "ns3/boolean.h"
#include <algorithm>

namespace secureai
{

NS_OBJECT_ENSURE_REGISTERED(GatedA3);

ns3::TypeId
GatedA3::GetTypeId()
{
    static ns3::TypeId tid = ns3::TypeId("secureai::GatedA3")
                                 .SetParent<ns3::NrA3RsrpHandoverAlgorithm>()
                                 .AddConstructor<GatedA3>()
                                 .AddAttribute("ObserveCandidateChanges",
                                     "Request A3 leave reports during asynchronous verification",
                                     ns3::BooleanValue(false),
                                     ns3::MakeBooleanAccessor(&GatedA3::m_observeCandidates),
                                     ns3::MakeBooleanChecker());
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
    if (m_observeCandidates)
        config.reportOnLeave = true;
    m_reportIds = m_rrc->AddUeMeasReportConfigForHandover(config);
    return m_reportIds;
}

void
GatedA3::DoReportUeMeas(uint16_t rnti, ns3::NrRrcSap::MeasResults results)
{
    m_nominated = false;
    if (observeA3 &&
        std::find(m_reportIds.begin(), m_reportIds.end(), results.measId) != m_reportIds.end())
        observeA3(rnti, results);
    NrA3RsrpHandoverAlgorithm::DoReportUeMeas(rnti, results);
    if (withdraw && !m_nominated &&
        std::find(m_reportIds.begin(), m_reportIds.end(), results.measId) != m_reportIds.end())
        withdraw(rnti);
}

void
GatedA3::TriggerHandover(uint16_t rnti, uint16_t target)
{
    m_nominated = true;
    if (requestVerification)
    {
        requestVerification(rnti, target);
    }
    else if (authorize && authorize(rnti, target))
    {
        StartVerifiedHandover(rnti, target);
    }
}

void
GatedA3::StartVerifiedHandover(uint16_t rnti, uint16_t target)
{
    m_rrc->TriggerHandover(rnti, target);
}

} // namespace secureai
