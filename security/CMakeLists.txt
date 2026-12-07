cmake_minimum_required(VERSION 3.25)
project(SecureAIHO LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
find_package(OpenSSL 3.0 REQUIRED COMPONENTS Crypto)

add_library(handover-security handover-security.cc)
target_include_directories(handover-security PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(handover-security PUBLIC OpenSSL::Crypto)

enable_testing()
add_executable(handover-security-test ../tests/handover-security-test.cc)
target_link_libraries(handover-security-test PRIVATE handover-security)
add_test(NAME handover-security COMMAND handover-security-test)
add_executable(handover-defense-fixtures ../tests/handover-defense-fixtures.cc)
target_link_libraries(handover-defense-fixtures PRIVATE handover-security)
add_test(NAME handover-defense-fixtures COMMAND handover-defense-fixtures)
add_library(handover-policy ../decision_engine/handover-policy.cc)
target_include_directories(handover-policy PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../decision_engine")
add_executable(handover-policy-test ../tests/handover-policy-test.cc)
target_link_libraries(handover-policy-test PRIVATE handover-policy)
add_test(NAME handover-policy COMMAND handover-policy-test)

set(NS3_BUILD "" CACHE PATH "Build directory of the pinned ns-3.49 default-profile build")
if(NS3_BUILD)
    add_executable(secureai-ho-secure ../simulation/secureai-ho-baseline.cc gated-a3.cc async-verification.cc)
    target_compile_definitions(secureai-ho-secure PRIVATE SECUREAI_SECURITY)
    target_include_directories(secureai-ho-secure SYSTEM PRIVATE "${NS3_BUILD}/include")
    target_link_libraries(secureai-ho-secure PRIVATE handover-security handover-policy)
    foreach(module nr applications internet mobility network core point-to-point)
        find_library(NS3_${module} NAMES "ns3.49-${module}-default"
                     PATHS "${NS3_BUILD}/lib" NO_DEFAULT_PATH REQUIRED)
        target_link_libraries(secureai-ho-secure PRIVATE "${NS3_${module}}")
    endforeach()
    add_executable(secureai-ho-transport ../simulation/secureai-ho-transport.cc)
    target_include_directories(secureai-ho-transport SYSTEM PRIVATE "${NS3_BUILD}/include")
    target_link_libraries(secureai-ho-transport PRIVATE handover-security "${NS3_point-to-point}"
                          "${NS3_internet}" "${NS3_network}" "${NS3_core}")
    add_test(NAME transport-timely COMMAND secureai-ho-transport
             --oneWayMs=10 --deadlineMs=100 --expect=accepted --expectTarget=accepted)
    add_test(NAME transport-late-confirmation COMMAND secureai-ho-transport
             --oneWayMs=60 --deadlineMs=100 --expect=timeout --expectTarget=accepted)
    add_test(NAME transport-expired-request COMMAND secureai-ho-transport
             --oneWayMs=110 --deadlineMs=300 --expect=timeout --expectTarget=expired)
    add_test(NAME secure-handover COMMAND secureai-ho-secure --handover=secure)
    add_test(NAME deny-unprovisioned COMMAND secureai-ho-secure --handover=secure-unprovisioned)
    add_test(NAME deny-invalid-key COMMAND secureai-ho-secure --handover=secure-invalid-key)
    add_test(NAME review-high-risk
             COMMAND secureai-ho-secure --handover=secure --riskFixture=high)
    add_test(NAME deny-invalid-key-low-risk
             COMMAND secureai-ho-secure --handover=secure-invalid-key --riskFixture=low)
    add_test(NAME a3-network-confirmation COMMAND secureai-ho-secure
             --handover=secure --networkAuth=1)
    add_test(NAME a3-network-timeout COMMAND secureai-ho-secure
             --handover=secure --networkAuth=1 --networkDelayMs=60 --expectNetworkReject=1)
    add_test(NAME a3-network-stale-candidate COMMAND secureai-ho-secure
             --handover=secure --networkAuth=1 --candidateValidityMs=10 --expectNetworkReject=1)
    add_test(NAME a3-network-invalid-key COMMAND secureai-ho-secure
             --handover=secure-invalid-key --networkAuth=1)
    add_test(NAME a3-network-unprovisioned COMMAND secureai-ho-secure
             --handover=secure-unprovisioned --networkAuth=1)
    add_test(NAME a3-network-review COMMAND secureai-ho-secure
             --handover=secure --networkAuth=1 --riskFixture=high)
    add_executable(async-verification-test ../tests/async-verification-test.cc
                   gated-a3.cc async-verification.cc)
    target_include_directories(async-verification-test SYSTEM PRIVATE "${NS3_BUILD}/include")
    target_link_libraries(async-verification-test PRIVATE handover-security
                          "${NS3_nr}" "${NS3_core}")
    foreach(fixture duplicate superseded withdrawn connection-loss confirmation-first timeout-first
                    renew-expired two-neighbours)
        add_test(NAME async-${fixture} COMMAND async-verification-test ${fixture})
    endforeach()
    add_test(NAME three-gnb-admitted COMMAND secureai-ho-secure
             --threeGnb=1 --networkAuth=1 --handover=secure)
    add_test(NAME three-gnb-invalid-key COMMAND secureai-ho-secure
             --threeGnb=1 --networkAuth=1 --handover=secure-invalid-key)
    add_test(NAME three-gnb-timeout COMMAND secureai-ho-secure
             --threeGnb=1 --networkAuth=1 --handover=secure --networkDelayMs=60 --expectNetworkReject=1)
endif()
