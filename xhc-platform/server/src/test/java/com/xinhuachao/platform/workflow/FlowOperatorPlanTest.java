package com.xinhuachao.platform.workflow;
import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FlowOperatorPlanTest {
 Map<String,Object> rule(String mode,int batch,String... users){var r=new LinkedHashMap<String,Object>();r.put("mode",mode);r.put("batch",batch);r.put("users",new ArrayList<>(List.of(users)));r.put("done",new ArrayList<String>());return r;}
 @Test void anyDoesNotCompleteOtherRulesAndCopyDoesNotVote(){var p=List.of(rule("ANY",0,"a","b"),rule("ALL",0,"c","d"),rule("COPY",0,"e"),rule("COPY_ACK",1,"f"));assertEquals(List.of("a","b","c","d"),FlowOperatorPlan.active(p));FlowOperatorPlan.approve(p,"a");assertEquals(List.of("c","d"),FlowOperatorPlan.active(p));FlowOperatorPlan.approve(p,"c");assertEquals(List.of("d"),FlowOperatorPlan.active(p));FlowOperatorPlan.approve(p,"d");FlowOperatorPlan.takeCopies(p);assertEquals(List.of("f"),FlowOperatorPlan.active(p));assertTrue(FlowOperatorPlan.acknowledgement(p,"f"));FlowOperatorPlan.approve(p,"f");assertTrue(FlowOperatorPlan.active(p).isEmpty());}
 @Test void sequentialRulesAndBatchBoundariesCannotBeSkipped(){var p=List.of(rule("SEQUENTIAL",2,"a","b"),rule("ALL",3,"c"));assertThrows(RuntimeException.class,()->FlowOperatorPlan.approve(p,"b"));assertThrows(RuntimeException.class,()->FlowOperatorPlan.approve(p,"c"));FlowOperatorPlan.approve(p,"a");assertEquals(List.of("b"),FlowOperatorPlan.active(p));}
 @Test void mixedApprovalAndAcknowledgementForSamePersonAllowsOneSubmission(){var p=List.of(rule("ALL",0,"a"),rule("COPY_ACK",0,"a"));assertFalse(FlowOperatorPlan.acknowledgement(p,"a"));FlowOperatorPlan.approve(p,"a");assertTrue(FlowOperatorPlan.active(p).isEmpty());}
 @Test void transferChangesOnlyCurrentPersonsPendingRules(){var p=List.of(rule("ALL",0,"a","b"),rule("ALL",1,"a"));FlowOperatorPlan.replace(p,"a","c");assertEquals(List.of("c","b"),FlowOperatorPlan.active(p));assertEquals(List.of("a"),p.get(1).get("users"));}
}
