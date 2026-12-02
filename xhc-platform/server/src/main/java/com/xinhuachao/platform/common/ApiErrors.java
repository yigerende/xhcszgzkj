package com.xinhuachao.platform.common;

import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.dao.DataIntegrityViolationException;

@RestControllerAdvice
public class ApiErrors {
    @ExceptionHandler(com.xinhuachao.platform.audit.AuditService.Unavailable.class)
    ResponseEntity<?> auditUnavailable(Exception e) {
        com.xinhuachao.platform.audit.AuditContext.reason("AUDIT_UNAVAILABLE");
        return ResponseEntity.status(503).body(Map.of("message","审计写入异常，业务未提交，请稍后重试"));
    }
    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<?> business(ResponseStatusException e) {return ResponseEntity.status(e.getStatusCode()).body(Map.of("message",e.getReason()==null?"请求失败":e.getReason()));}
    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<?> validation(MethodArgumentNotValidException e) {return ResponseEntity.badRequest().body(Map.of("message","请检查必填项、长度和数据格式"));}
    @ExceptionHandler(DataIntegrityViolationException.class)
    ResponseEntity<?> conflict(DataIntegrityViolationException e) {
        String reason=e.getMostSpecificCause().getMessage();
        if(reason!=null&&reason.contains("Predecessor cycle"))return ResponseEntity.status(409).body(Map.of("message","前置记录不能是自身，也不能形成循环依赖"));
        if(reason!=null&&reason.contains("Predecessor scope mismatch"))return ResponseEntity.status(409).body(Map.of("message","请选择同组且有效的前置记录"));
        if(reason!=null&&reason.contains("Predecessor has active dependents"))return ResponseEntity.status(409).body(Map.of("message","已有记录依赖此项，请先调整依赖关系"));
        if(reason!=null&&reason.contains("Reference approval required"))return ResponseEntity.status(409).body(Map.of("message","来源单据尚未审批通过，不能继续执行"));
        if(reason!=null&&reason.contains("Reference state not allowed"))return ResponseEntity.status(409).body(Map.of("message","来源单据尚未进入允许办理的状态"));
        if(reason!=null&&reason.contains("Reference source unavailable"))return ResponseEntity.status(409).body(Map.of("message","来源单据不可用，或已有下游单据不能归档"));
        if(reason!=null&&reason.contains("Cumulative quantity exceeds approved source"))return ResponseEntity.status(409).body(Map.of("message","累计数量超过来源可执行数量，请核对已登记的分批单据；归档不返还数量"));
        if(reason!=null&&reason.contains("Reference quantity cannot be negative"))return ResponseEntity.status(409).body(Map.of("message","执行数量不能为负数"));
        if(reason!=null&&reason.contains("Configured business key already exists"))return ResponseEntity.status(409).body(Map.of("message","相同业务键的记录已存在，请勿重复建账"));
        if(reason!=null&&(reason.contains("Configured record is locked")||reason.contains("Locked records cannot be archived")))return ResponseEntity.status(409).body(Map.of("message","记录已经锁定，不能修改或归档；请按更正流程处理"));
        if(reason!=null&&reason.contains("Configured business key is too long"))return ResponseEntity.badRequest().body(Map.of("message","唯一键内容过长，请缩短标识字段"));
        return ResponseEntity.status(409).body(Map.of("message","数据已变更或存在关联约束，请刷新后重试"));}
}
