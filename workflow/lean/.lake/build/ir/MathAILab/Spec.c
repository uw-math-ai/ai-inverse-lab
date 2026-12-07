// Lean compiler output
// Module: MathAILab.Spec
// Imports: public import Init public meta import Init public import Lean
#include <lean/lean.h>
#if defined(__clang__)
#pragma clang diagnostic ignored "-Wunused-parameter"
#pragma clang diagnostic ignored "-Wunused-label"
#elif defined(__GNUC__) && !defined(__CLANG__)
#pragma GCC diagnostic ignored "-Wunused-parameter"
#pragma GCC diagnostic ignored "-Wunused-label"
#pragma GCC diagnostic ignored "-Wunused-but-set-variable"
#endif
#ifdef __cplusplus
extern "C" {
#endif
LEAN_EXPORT lean_object* lp_mathai_MathAILab_oneStepReturn___redArg(lean_object*, lean_object*, lean_object*, lean_object*);
LEAN_EXPORT lean_object* lp_mathai_MathAILab_oneStepReturn(lean_object*, lean_object*, lean_object*, lean_object*, lean_object*);
LEAN_EXPORT lean_object* lp_mathai_MathAILab_recoverPotential___redArg(lean_object*, lean_object*, lean_object*, lean_object*);
LEAN_EXPORT lean_object* lp_mathai_MathAILab_recoverPotential(lean_object*, lean_object*, lean_object*, lean_object*, lean_object*);
LEAN_EXPORT lean_object* lp_mathai_MathAILab_oneStepReturn___redArg(lean_object* v_inst_1_, lean_object* v_h_2_, lean_object* v_rate_3_, lean_object* v_q_4_){
_start:
{
lean_object* v_toCommRing_5_; lean_object* v_toSemiring_6_; lean_object* v_toSub_7_; lean_object* v_toAdd_8_; lean_object* v_toMul_9_; lean_object* v_ofNat_10_; lean_object* v___x_11_; lean_object* v___x_12_; lean_object* v___x_13_; lean_object* v___x_14_; lean_object* v___x_15_; 
v_toCommRing_5_ = lean_ctor_get(v_inst_1_, 0);
lean_inc_ref(v_toCommRing_5_);
lean_dec_ref(v_inst_1_);
v_toSemiring_6_ = lean_ctor_get(v_toCommRing_5_, 0);
lean_inc_ref(v_toSemiring_6_);
v_toSub_7_ = lean_ctor_get(v_toCommRing_5_, 2);
lean_inc(v_toSub_7_);
lean_dec_ref(v_toCommRing_5_);
v_toAdd_8_ = lean_ctor_get(v_toSemiring_6_, 0);
lean_inc(v_toAdd_8_);
v_toMul_9_ = lean_ctor_get(v_toSemiring_6_, 1);
lean_inc(v_toMul_9_);
v_ofNat_10_ = lean_ctor_get(v_toSemiring_6_, 3);
lean_inc(v_ofNat_10_);
lean_dec_ref(v_toSemiring_6_);
v___x_11_ = lean_unsigned_to_nat(1u);
v___x_12_ = lean_apply_1(v_ofNat_10_, v___x_11_);
v___x_13_ = lean_apply_2(v_toAdd_8_, v_rate_3_, v_q_4_);
v___x_14_ = lean_apply_2(v_toMul_9_, v_h_2_, v___x_13_);
v___x_15_ = lean_apply_2(v_toSub_7_, v___x_12_, v___x_14_);
return v___x_15_;
}
}
LEAN_EXPORT lean_object* lp_mathai_MathAILab_oneStepReturn(lean_object* v_K_16_, lean_object* v_inst_17_, lean_object* v_h_18_, lean_object* v_rate_19_, lean_object* v_q_20_){
_start:
{
lean_object* v___x_21_; 
v___x_21_ = lp_mathai_MathAILab_oneStepReturn___redArg(v_inst_17_, v_h_18_, v_rate_19_, v_q_20_);
return v___x_21_;
}
}
LEAN_EXPORT lean_object* lp_mathai_MathAILab_recoverPotential___redArg(lean_object* v_inst_22_, lean_object* v_h_23_, lean_object* v_rate_24_, lean_object* v_observed_25_){
_start:
{
lean_object* v_toCommRing_26_; lean_object* v_toSemiring_27_; lean_object* v_toDiv_28_; lean_object* v_toSub_29_; lean_object* v_ofNat_30_; lean_object* v___x_31_; lean_object* v___x_32_; lean_object* v___x_33_; lean_object* v___x_34_; lean_object* v___x_35_; 
v_toCommRing_26_ = lean_ctor_get(v_inst_22_, 0);
lean_inc_ref(v_toCommRing_26_);
v_toSemiring_27_ = lean_ctor_get(v_toCommRing_26_, 0);
lean_inc_ref(v_toSemiring_27_);
v_toDiv_28_ = lean_ctor_get(v_inst_22_, 2);
lean_inc(v_toDiv_28_);
lean_dec_ref(v_inst_22_);
v_toSub_29_ = lean_ctor_get(v_toCommRing_26_, 2);
lean_inc_n(v_toSub_29_, 2);
lean_dec_ref(v_toCommRing_26_);
v_ofNat_30_ = lean_ctor_get(v_toSemiring_27_, 3);
lean_inc(v_ofNat_30_);
lean_dec_ref(v_toSemiring_27_);
v___x_31_ = lean_unsigned_to_nat(1u);
v___x_32_ = lean_apply_1(v_ofNat_30_, v___x_31_);
v___x_33_ = lean_apply_2(v_toSub_29_, v___x_32_, v_observed_25_);
v___x_34_ = lean_apply_2(v_toDiv_28_, v___x_33_, v_h_23_);
v___x_35_ = lean_apply_2(v_toSub_29_, v___x_34_, v_rate_24_);
return v___x_35_;
}
}
LEAN_EXPORT lean_object* lp_mathai_MathAILab_recoverPotential(lean_object* v_K_36_, lean_object* v_inst_37_, lean_object* v_h_38_, lean_object* v_rate_39_, lean_object* v_observed_40_){
_start:
{
lean_object* v___x_41_; 
v___x_41_ = lp_mathai_MathAILab_recoverPotential___redArg(v_inst_37_, v_h_38_, v_rate_39_, v_observed_40_);
return v___x_41_;
}
}
lean_object* initialize_Init(uint8_t builtin);
lean_object* initialize_Init(uint8_t builtin);
lean_object* initialize_Lean(uint8_t builtin);
void lean_initialize();
static bool _G_initialized = false;
LEAN_EXPORT lean_object* initialize_mathai_MathAILab_Spec(uint8_t builtin) {
lean_object * res;
if (_G_initialized) return lean_io_result_mk_ok(lean_box(0));
_G_initialized = true;
lean_initialize();
res = initialize_Init(builtin);
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_Init(builtin);
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_Lean(builtin);
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
return lean_io_result_mk_ok(lean_box(0));
}
#ifdef __cplusplus
}
#endif
