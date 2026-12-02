package com.xinhuachao.platform.identity;

import java.util.*;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;

class AccessPolicySnapshotTest {
    private final JdbcClient db=mock(JdbcClient.class,RETURNS_DEEP_STUBS);
    private final AtomicBoolean granted=new AtomicBoolean(true);
    private final AccessPolicy policy=new AccessPolicy(db);

    @BeforeEach void setup() throws java.sql.SQLException {
        var row=mock(java.sql.ResultSet.class);
        when(row.getString("id")).thenReturn("records:write");
        var statement=db.sql(contains("WITH RECURSIVE ancestors")).param(eq("u"),anyString());
        doAnswer(call->{
            org.springframework.jdbc.core.RowMapper<?> mapper=call.getArgument(0);
            var query=mock(JdbcClient.MappedQuerySpec.class);
            doAnswer(read->granted.get()?List.of(mapper.mapRow(row,0)):List.of()).when(query).list();
            return query;
        }).when(statement).query(any(org.springframework.jdbc.core.RowMapper.class));
        newRequest();
    }
    @AfterEach void cleanup(){RequestContextHolder.resetRequestAttributes();}
    private void newRequest(){RequestContextHolder.setRequestAttributes(new ServletRequestAttributes(new MockHttpServletRequest()));}
    private boolean allowed(){return policy.permissions("employee").contains("records:write");}

    @Test void newRequestRechecksRevocation(){assertTrue(allowed());granted.set(false);newRequest();assertFalse(allowed());}
    @Test void businessLockDiscardsEarlierRead(){assertTrue(allowed());granted.set(false);policy.lockUse();assertFalse(allowed());}
    @Test void configurationTransactionAlwaysSeesItsOwnChanges(){
        assertTrue(allowed());policy.lockChanges();granted.set(false);assertFalse(allowed());
        granted.set(true);assertTrue(allowed());granted.set(false);assertFalse(allowed());
    }
    @Test void nestedSharedLockDoesNotEnableCacheAfterConfigurationChange(){
        policy.lockChanges();policy.lockUse();assertTrue(allowed());granted.set(false);assertFalse(allowed());
    }
    @Test void backgroundWorkAlwaysReadsCurrentGrants(){
        RequestContextHolder.resetRequestAttributes();assertTrue(allowed());granted.set(false);assertFalse(allowed());
    }
    @Test void readSnapshotIsLimitedToOneRequest(){
        assertTrue(allowed());granted.set(false);assertTrue(allowed());newRequest();assertFalse(allowed());
    }
}
